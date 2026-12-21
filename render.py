"""Grafica pygame: terreno, batteri, pannello statistiche, grafico."""
import colorsys
from collections import defaultdict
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
SCAV_COLOR = (150, 30, 50)
CANN_BORDER = (255, 215, 60)
CORPSE_COLOR = (150, 140, 125)
POND_COLOR = (22, 48, 100)
POND_EDGE = (70, 125, 200)
RIVER_COLOR = (28, 62, 120)   # FIUMI
RIVER_FLOW_COLOR = (70, 120, 190)
PROTO_COLOR = (120, 95, 150)      # PROTOZOI
PROTO_INFECTED = (95, 120, 110)
PROTO_EDGE = (190, 160, 230)
PROTO_NUCLEUS = (70, 45, 100)
PROTO_VACUOLE = (170, 150, 90)
VEG_COLOR = (110, 200, 255)

# Tinte dei vegetariani: tutto lo spettro TRANNE i rossi/arancio/rosa,
# riservati ai carnivori. Il gene "hue" (0..1) viene mappato in questo intervallo.
VEG_HUE_MIN, VEG_HUE_MAX = 0.16, 0.80


BIOFILM_COLOR = (38, 66, 44)
WALL_COLOR = (120, 120, 130)
BRUSHES = ["nessuno", "oasi", "muro", "acqua", "tossine", "gomma", "premia", "punisci"]
# OCCHI: colore dei raggi per tipo visto (cibo, acqua, compagno, muro, nemico)
ROLE_COLORS = {"raccoglitore": (120, 230, 110), "riproduttore": (255, 140, 200),
               "difensore": (255, 160, 50)}
FARM_COLOR = (90, 120, 40)
EYE_COLORS = [(110, 220, 110), (90, 160, 255), (200, 200, 200), (150, 150, 160), (255, 70, 60)]
SPORE_COLOR = (165, 130, 75)
INFECT_COLOR = (200, 90, 240)
# mappe dell'ambiente (tasto T)
BDELLO_COLOR = (250, 230, 60)
CAPSULE_COLOR = (170, 200, 230)
OVERLAYS = ["nessuna", "temperatura", "pH", "tossine", "rifiuti", "fagi", "quorum", "nutrienti diffusi",
            "colonie (batteriocine)", "ossigeno", "acetato", "ferro", "segnali di morte",
            "azoto", "umidità", "sale"]


class Renderer:
    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", 14)
        self.big = pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", 18, bold=True)
        self.arena_result = None     # classifica dell'ultima arena (tasto P)
        self.small = pygame.font.SysFont("menlo,consolas,dejavusansmono,monospace", 11)
        self.show_food = True
        self.show_senses = False
        self._color_cache = {}
        self._mini_food = None
        self._food_surf = None
        self._food_key = None
        self._mini_tick = 0
        self.cam_x = self.cam_y = 0.0
        self.zoom = 1.0
        self._dot_cache = {}
        self.center_on(C.WORLD_W / 2, C.WORLD_H / 2)
        self._levels = 12   # livelli di grandezza dei granuli di cibo
        self.overlay = 0    # mappa dell'ambiente mostrata (OVERLAYS)
        self._ov_surf = None
        self._ov_key = None
        self.show_tree = False
        self.show_graphs = False   # finestra dei grafici storici (H)
        self.show_help = False     # elenco dei comandi (F1 o ?)
        self.show_brain = False    # cervello del selezionato (B)
        self.follow = False        # la telecamera segue il selezionato (I)
        self.brush = 0             # pennello da "dio" (0 = nessuno)
        self.toast_text, self.toast_until = "", 0
        self._wall_surf = None
        self._wall_key = None

    # --- vista (camera) e zoom ----------------------------------------------
    # cam_x, cam_y = angolo in alto a sinistra della vista, in coordinate del
    # campo; zoom = pixel dello schermo per pixel del campo (1 = dimensione reale).
    @property
    def view_w(self):
        return C.VIEW_W / self.zoom      # larghezza della vista nel campo

    @property
    def view_h(self):
        return C.VIEW_H / self.zoom

    def center_on(self, x, y):
        self.cam_x = x - self.view_w / 2
        self.cam_y = y - self.view_h / 2
        self._clamp()

    def pan(self, dx, dy):
        """Sposta la vista di dx, dy pixel DELLO SCHERMO."""
        self.cam_x += dx / self.zoom
        self.cam_y += dy / self.zoom
        self._clamp()

    def zoom_at(self, factor, sx=None, sy=None):
        """Zoom tenendo fermo il punto dello schermo (sx, sy) (default: centro)."""
        if sx is None:
            sx, sy = C.VIEW_W / 2, C.VIEW_H / 2
        wx, wy = self.screen_to_world(sx, sy)
        self.zoom = max(C.ZOOM_MIN, min(C.ZOOM_MAX, self.zoom * factor))
        self.cam_x = wx - sx / self.zoom
        self.cam_y = wy - sy / self.zoom
        self._clamp()

    def _clamp(self):
        for attr, size, world in (("cam_x", self.view_w, C.WORLD_W), ("cam_y", self.view_h, C.WORLD_H)):
            v = getattr(self, attr)
            v = (world - size) / 2 if size >= world else max(0.0, min(v, world - size))
            setattr(self, attr, v)

    def screen_to_world(self, sx, sy):
        return self.cam_x + sx / self.zoom, self.cam_y + sy / self.zoom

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
            kinds = np.asarray(C.FOOD_KIND_COLOR, np.float32) * 0.4
            rich = kinds[world.food_kind[np.ix_(xs, ys)]]
            rgb = base + (rich - base) * f
            if world.has_rivers:
                rgb[world.river[np.ix_(xs, ys)]] = RIVER_COLOR
            self._mini_food = pygame.surfarray.make_surface(rgb.astype(np.uint8))
            self._mini_tick = world.tick
        scr = self.screen
        scr.blit(self._mini_food, r.topleft)
        sx, sy = r.w / C.WORLD_W, r.h / C.WORLD_H
        for px, py, pr in world.ponds:
            pygame.draw.circle(scr, POND_COLOR, (r.x + int(px * sx), r.y + int(py * sy)),
                               max(1, int(pr * sx)))
        cols = world.colonies.list
        for b in world.bacteria:
            # (vegetariani: il colore della loro colonia)
            col = ((CANN_BORDER if b.cannibal else SCAV_COLOR if b.scavenger else CARN_COLOR)
                   if b.predator else self._color(cols[b.colony].hue, 1.0) if b.colony < len(cols) else VEG_COLOR)
            scr.fill(col, (r.x + int(b.x * sx), r.y + int(b.y * sy), 2, 2))
        for p in world.protozoa.list:
            scr.fill(PROTO_EDGE, (r.x + int(p.x * sx) - 1, r.y + int(p.y * sy) - 1, 4, 4))
        # la vista attuale
        vr = pygame.Rect(r.x + int(self.cam_x * sx), r.y + int(self.cam_y * sy),
                         max(2, int(self.view_w * sx)), max(2, int(self.view_h * sy)))
        if world.has_walls:
            ww = world.walls[::max(1, world.gw // r.w), ::max(1, world.gh // r.h)]
            ii, jj = np.nonzero(ww)
            fx, fy = r.w / ww.shape[0], r.h / ww.shape[1]
            for i, j in zip(ii[::3], jj[::3]):
                scr.fill(WALL_COLOR, (r.x + int(i * fx), r.y + int(j * fy), 1, 1))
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
        # Si disegnano solo le celle visibili, alla scala dello zoom.
        n = C.FOOD_CELL
        z = self.zoom
        i0, j0 = max(0, int(self.cam_x // n)), max(0, int(self.cam_y // n))
        i1 = min(world.gw, int((self.cam_x + self.view_w) // n) + 1)
        j1 = min(world.gh, int((self.cam_y + self.view_h) // n) + 1)
        m = max(1, int(round(n * z)))          # lato di una cella sullo schermo
        ox = int(round((i0 * n - self.cam_x) * z))
        oy = int(round((j0 * n - self.cam_y) * z))
        key = (i0, j0, m, world.tick // C.FOOD_UPDATE_EVERY, id(world.food))
        if key != self._food_key or world.food_dirty:
            f = np.clip(world.food[i0:i1, j0:j1] / C.FOOD_MAX, 0, 1)
            gw, gh = f.shape
            base = np.array(BG, dtype=np.float32)
            # TIPI DI CIBO: ogni cella ha il colore del suo tipo
            kinds = np.asarray(C.FOOD_KIND_COLOR, dtype=np.float32)
            grain = kinds[world.food_kind[i0:i1, j0:j1]]          # (gw, gh, 3)
            if m >= 4:
                # zoom vicino: granuli
                dots = self._dots_for(m)
                lvl = (f * (self._levels - 1) + 0.5).astype(np.int32)
                mask = dots[lvl].transpose(0, 2, 1, 3).reshape(gw * m, gh * m)
                glow = np.repeat(np.repeat(f, m, 0), m, 1)
                g_big = np.repeat(np.repeat(grain, m, 0), m, 1)
                halo = base + (g_big * 0.27 - base) * 0.9
                rgb = base + (halo - base) * glow[..., None]
                rgb += (g_big - rgb) * (mask * (0.35 + 0.65 * glow))[..., None]
                if world.has_rivers:
                    riv = world.river[i0:i1, j0:j1]
                    if riv.any():
                        rbig = np.repeat(np.repeat(riv, m, 0), m, 1)
                        rgb[rbig] = RIVER_COLOR
                surf = pygame.surfarray.make_surface(rgb.astype(np.uint8))
            else:
                # zoom lontano: un colore per cella, poi ingrandito
                rgb = base + ((grain * 0.75) - base) * f[..., None]   # (gw, gh, 3)
                if world.has_rivers:
                    rgb[world.river[i0:i1, j0:j1]] = RIVER_COLOR
                surf = pygame.surfarray.make_surface(rgb.astype(np.uint8))
                surf = pygame.transform.scale(surf, (max(1, int(gw * n * z)), max(1, int(gh * n * z))))
            self._food_surf, self._food_key = surf, key
            world.food_dirty = False
        self.screen.fill(BG, view)
        self.screen.set_clip(view)
        self.screen.blit(self._food_surf, (ox, oy))
        self.screen.set_clip(None)

    def _dots_for(self, m):
        dots = self._dot_cache.get(m)
        if dots is None:
            yy, xx = np.mgrid[:m, :m]
            d = np.sqrt((xx - (m - 1) / 2) ** 2 + (yy - (m - 1) / 2) ** 2)
            dots = np.stack([(d <= (m / 2) * np.sqrt(k / (self._levels - 1))).astype(np.float32)
                             for k in range(self._levels)])
            self._dot_cache[m] = dots
        return dots

    # --- batteri ------------------------------------------------------------
    def _color(self, hue, energy_frac, carnivore=False, scavenger=False):
        key = (round(hue, 2), round(energy_frac, 1), carnivore, scavenger)
        c = self._color_cache.get(key)
        if c is None:
            v = 0.45 + 0.55 * energy_frac
            if scavenger:      # saprofago: rosso scuro (bordeaux)
                r, g, b = colorsys.hsv_to_rgb(0.97, 0.75, 0.35 + 0.3 * energy_frac)
            elif carnivore:    # predatore: rosso vivo
                r, g, b = colorsys.hsv_to_rgb(0.0, 0.85, 0.5 + 0.5 * energy_frac)
            else:
                h = VEG_HUE_MIN + (VEG_HUE_MAX - VEG_HUE_MIN) * hue
                r, g, b = colorsys.hsv_to_rgb(h, 0.65, v)
            c = (int(r * 255), int(g * 255), int(b * 255))
            self._color_cache[key] = c
        return c

    @staticmethod
    def _eyes(world, b, px, py, r):
        """Due occhi sul davanti. Le pupille guardano dove il batterio sta per
        andare: la direzione attuale più la rotazione decisa dal cervello.
        Ogni tanto sbattono le palpebre."""
        scr = pygame.display.get_surface()
        h = b.heading
        ch, sh = math.cos(h), math.sin(h)
        look = h + b.last_turn * 1.2            # dove gira (esagerato per vederlo)
        if not b.predator and b.alarm > 0.3:    # in allarme: guarda il pericolo
            look = math.atan2(b.alarm_y - b.y, b.alarm_x - b.x)
        if b.target is not None and b.predator and b.target.alive:
            look = math.atan2(b.target.y - b.y, b.target.x - b.x)   # fissa la preda
        lc, ls = math.cos(look), math.sin(look)
        er = max(1.5, r * 0.36)                 # raggio dell'occhio
        pr = max(1.0, er * 0.5)                 # raggio della pupilla
        blink = (world.tick + b.id * 37) % 240 < 6 or b.dormant   # in letargo dorme
        for side in (-1, 1):
            ex = px + ch * r * 0.75 - sh * side * r * 0.42
            ey = py + sh * r * 0.75 + ch * side * r * 0.42
            if blink:
                pygame.draw.line(scr, (20, 20, 20), (ex - sh * er, ey + ch * er),
                                 (ex + sh * er, ey - ch * er), 1)
                continue
            pygame.draw.circle(scr, (250, 250, 250), (int(ex), int(ey)), int(round(er)))
            pygame.draw.circle(scr, (15, 15, 25),
                               (int(ex + lc * (er - pr)), int(ey + ls * (er - pr))), int(round(pr)))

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
        """Disegno "contestuale": da vicino forma, flagello e nucleoide; da
        lontano solo un punto colorato."""
        scr = self.screen
        scr.set_clip((0, 0, C.VIEW_W, C.VIEW_H))
        cx, cy, z = self.cam_x, self.cam_y, self.zoom
        m = 120 / z  # margine: disegna anche ciò che sta appena fuori dalla vista
        x0, y0 = cx - m, cy - m
        x1, y1 = cx + self.view_w + m, cy + self.view_h + m

        def visible(x, y):
            return x0 < x < x1 and y0 < y < y1

        def S(x, y):
            return (x - cx) * z, (y - cy) * z

        # POZZE D'ACQUA: dischi azzurri con un bordo più chiaro
        for px_, py_, pr_ in world.ponds:
            if not (x0 - pr_ < px_ < x1 + pr_ and y0 - pr_ < py_ < y1 + pr_):
                continue
            sx_, sy_ = S(px_, py_)
            rr = max(1, int(pr_ * z))
            pygame.draw.circle(scr, POND_COLOR, (int(sx_), int(sy_)), rr)
            if rr > 4:
                pygame.draw.circle(scr, POND_EDGE, (int(sx_), int(sy_)), rr, max(1, int(3 * z)))

        # FIUMI: trattini chiari che scorrono con la corrente
        if world.has_rivers and z > 0.08:
            step = 10                                  # un trattino ogni 10 punti (200 px)
            off = (world.tick // 4) % step
            for line in world.river_lines:
                for k in range(off, len(line) - 2, step):
                    xa, ya = line[k]
                    if not visible(xa, ya):
                        continue
                    xb, yb = line[k + 2]
                    pygame.draw.line(scr, RIVER_FLOW_COLOR, S(xa, ya), S(xb, yb), max(1, int(2 * z)))

        # MAPPA DELL'AMBIENTE (tasto T)
        if self.overlay:
            self._draw_overlay(world)
        # MURI (pennello o regioni isolate)
        if world.has_walls:
            self._draw_walls(world)
        # ORTI: quadratini verde oliva con un bordo
        if world.farms and z >= 0.15:
            n = C.FOOD_CELL
            for (i, j) in world.farms:
                fx, fy = i * n, j * n
                if x0 < fx < x1 and y0 < fy < y1:
                    sx_, sy_ = S(fx, fy)
                    pygame.draw.rect(scr, FARM_COLOR, (int(sx_), int(sy_), max(2, int(n * z)), max(2, int(n * z))), 1)

        # PROTOZOI: amebe con pseudopodi che si muovono, nucleo e vacuoli
        t = world.tick
        for p in world.protozoa.list:
            pr = p.radius
            if not (x0 - pr < p.x < x1 + pr and y0 - pr < p.y < y1 + pr):
                continue
            cxs, cys = S(p.x, p.y)
            rr = pr * z
            if rr < 3:
                pygame.draw.circle(scr, PROTO_COLOR, (int(cxs), int(cys)), 3)
                continue
            if getattr(p, "cyst", False):
                # CISTI: un guscio rotondo e spesso
                pygame.draw.circle(scr, PROTO_INFECTED, (int(cxs), int(cys)), int(rr * 0.7))
                pygame.draw.circle(scr, PROTO_EDGE, (int(cxs), int(cys)), int(rr * 0.7), max(2, int(4 * z)))
                continue
            pts = []
            for k in range(18):
                th = k * (2 * math.pi / 18)
                w_ = (1 + 0.16 * math.sin(3 * th + p.phase + t * 0.06)
                      + 0.09 * math.sin(5 * th - t * 0.04 + p.phase))
                pts.append((cxs + math.cos(th) * rr * w_, cys + math.sin(th) * rr * w_))
            pygame.draw.polygon(scr, PROTO_INFECTED if p.infected else PROTO_COLOR, pts)
            pygame.draw.polygon(scr, PROTO_EDGE, pts, max(1, int(2 * z)))
            pygame.draw.circle(scr, PROTO_NUCLEUS, (int(cxs + rr * 0.2), int(cys - rr * 0.15)), max(2, int(rr * 0.28)))
            for k in range(min(4, p.eaten)):
                a_ = p.phase * 3 + k * 1.7
                pygame.draw.circle(scr, PROTO_VACUOLE, (int(cxs + math.cos(a_) * rr * 0.5),
                                                        int(cys + math.sin(a_) * rr * 0.5)), max(1, int(rr * 0.12)))
            if p.infected and rr > 6:
                for k in range(5):
                    a_ = k * 1.3 + t * 0.02
                    pygame.draw.circle(scr, (120, 255, 140), (int(cxs + math.cos(a_) * rr * 0.4),
                                                              int(cys + math.sin(a_) * rr * 0.4)), max(1, int(rr * 0.07)))

        # BDELLOVIBRIO: piccolissimi, gialli, con una coda (flagello)
        for bx_, by_, hd_, _ in world.natura.bdellos:
            if x0 < bx_ < x1 and y0 < by_ < y1:
                sx_, sy_ = S(bx_, by_)
                rr = max(1, int(1.6 * z))
                pygame.draw.circle(scr, BDELLO_COLOR, (int(sx_), int(sy_)), rr)
                if z >= 0.8:
                    pygame.draw.line(scr, BDELLO_COLOR, (int(sx_), int(sy_)),
                                     (int(sx_ - math.cos(hd_) * 5 * z), int(sy_ - math.sin(hd_) * 5 * z)), 1)

        # BIOFILM: la matrice gelatinosa sotto i batteri che l'hanno formata
        for b in world.bacteria:
            if b.biofilm and visible(b.x, b.y):
                px_, py_ = S(b.x, b.y)
                pygame.draw.circle(scr, BIOFILM_COLOR, (int(px_), int(py_)),
                                   max(2, int(b.radius * 2.6 * z)))

        # CADAVERI: grigi, rimpiccioliscono man mano che vengono mangiati e
        # sbiadiscono man mano che si decompongono
        for c in world.corpses:
            if not visible(c.x, c.y):
                continue
            px, py = S(c.x, c.y)
            left = max(0.0, c.energy / c.energy0)
            fresh = c.ticks / C.CORPSE_TICKS
            k = 0.5 + 0.5 * fresh
            col = (int(95 * k + 20), int(88 * k + 18), int(80 * k + 18))
            r = c.radius * (0.4 + 0.6 * math.sqrt(left)) * z
            if r < 2.0:
                scr.fill(col, (int(px), int(py), 2, 2))
                continue
            pts = self._rod(px, py, c.heading, r)
            pygame.draw.polygon(scr, col, pts)
            pygame.draw.polygon(scr, (60, 55, 50), pts, 1)
            if r >= 3.5:   # occhi a X
                e = max(1.5, r * 0.25)
                ch, sh = math.cos(c.heading), math.sin(c.heading)
                for side in (-1, 1):
                    ex = px + ch * r * 0.75 - sh * side * r * 0.42
                    ey = py + sh * r * 0.75 + ch * side * r * 0.42
                    pygame.draw.line(scr, (30, 30, 30), (ex - e, ey - e), (ex + e, ey + e), 1)
                    pygame.draw.line(scr, (30, 30, 30), (ex - e, ey + e), (ex + e, ey - e), 1)

        # passaggi dell'allarme tra vegetariani (linee gialle tenui)
        if z >= 0.3:
            for v in world.bacteria:
                f = v.alarm_from
                if (f is not None and not v.predator and f.alive
                        and (visible(v.x, v.y) or visible(f.x, f.y))):
                    pygame.draw.line(scr, (120, 110, 40), S(v.x, v.y), S(f.x, f.y), 1)

        # collegamenti radio tra carnivori (chi ha ricevuto una segnalazione)
        for c in world.carnivores:
            if (c.alive and c.informer is not None and c.informer.alive
                    and (visible(c.x, c.y) or visible(c.informer.x, c.informer.y))):
                pygame.draw.line(scr, (120, 40, 40), S(c.x, c.y), S(c.informer.x, c.informer.y), 1)

        for b in world.bacteria:
            if not visible(b.x, b.y):
                continue
            px, py = S(b.x, b.y)
            r = b.radius * z
            ef = max(0.0, min(1.0, b.energy / b.max_energy))
            if b.spore:
                # SPORA: un granello rotondo e duro, senza occhi né coda
                rs = max(1, int(round(r * 0.7)))
                pygame.draw.circle(scr, SPORE_COLOR, (int(px), int(py)), rs)
                if rs > 2:
                    pygame.draw.circle(scr, (225, 200, 140), (int(px), int(py)), rs, 1)
                continue
            col = self._color(b.genome["hue"], ef, b.predator, b.scavenger)
            if b.feign:
                col = CORPSE_COLOR            # FINTA MORTE: sembra un cadavere
            elif b.lurking:
                col = (col[0] // 2, col[1] // 2, col[2] // 2)   # APPOSTATO: nell'ombra
            if b.infected:
                col = (col[0] // 2 + 90, col[1] // 2, col[2] // 2 + 110)   # infettato: violaceo
            camo = b.genome["camo"]
            if camo > 0.2:   # MIMETISMO: più scuro, si confonde con il fondo
                k = 1.0 - 0.6 * camo
                col = (int(col[0] * k), int(col[1] * k), int(col[2] * k))
            if r < 2.0:
                # molto lontano: un punto (i carnivori un po' più grandi)
                size = 3 if b.predator else 2
                scr.fill(col, (int(px) - 1, int(py) - 1, size, size))
                continue
            # FILAMENTO (risposta SOS): la cellula si allunga; PERSISTENTE: più scura
            if b.bdello:
                # BDELLOPLASTO: la preda gonfia e rotonda con il Bdellovibrio dentro
                pygame.draw.circle(scr, (col[0] // 2 + 60, col[1] // 2 + 60, col[2] // 2), (int(px), int(py)), int(r * 1.3))
                pygame.draw.circle(scr, BDELLO_COLOR, (int(px), int(py)), max(1, int(r * 0.4)))
                continue
            if b.genome["capsule"] >= 0.5 and r >= 3:
                # CAPSULA: un alone viscido attorno alla cellula
                pygame.draw.circle(scr, CAPSULE_COLOR, (int(px), int(py)), int(r * 1.9), 1)
            pts = self._rod(px, py, b.heading, r, 3.0 if b.filament else 1.5)
            if b.persister:
                col = (col[0] // 2, col[1] // 2, col[2] // 2)
            pygame.draw.polygon(scr, col, pts)
            if b.swarmer and r >= 3:   # SCIAMATORE: flagelli in più (bordo chiaro)
                pygame.draw.polygon(scr, (230, 255, 230), pts, 1)
            if b.cannibal:   # cannibale: bordo giallo
                pygame.draw.polygon(scr, CANN_BORDER, pts, max(1, int(z)))
            elif b.predator:   # bordo chiaro: si riconoscono meglio
                pygame.draw.polygon(scr, (255, 170, 150), pts, 1)
            if b.is_sentinel:  # VEDETTA: bordo bianco
                pygame.draw.polygon(scr, (240, 240, 240), pts, 1)
            if b.role is not None and r >= 2.5:
                # SPECIALIZZAZIONE: un puntino sul dorso (verde raccoglitore,
                # rosa riproduttore, arancio difensore)
                rc = ROLE_COLORS[b.role]
                bx_, by_ = px - math.cos(b.heading) * r * 0.8, py - math.sin(b.heading) * r * 0.8
                pygame.draw.circle(scr, rc, (int(bx_), int(by_)), max(1, int(r * 0.25)))
            if b.infected:     # infettato da un fago: bordo viola
                pygame.draw.polygon(scr, INFECT_COLOR, pts, max(1, int(z)))
            if r < 3.5:
                continue     # lontano: niente dettagli
            # flagello (coda): lungo 2 pixel, ondeggia; se scatta diventa bianco
            tail = max(1.0, C.TAIL_LENGTH * z)
            wig = math.sin(world.tick * 0.6 + b.id) * 0.6
            bx = px - math.cos(b.heading) * r * 1.5
            by = py - math.sin(b.heading) * r * 1.5
            tx = bx - math.cos(b.heading + wig) * tail
            ty = by - math.sin(b.heading + wig) * tail
            sprinting = b.last_sprint > 0.6 and not b.resting
            tail_col = (235, 235, 235) if sprinting else (col[0] // 2, col[1] // 2, col[2] // 2)
            pygame.draw.line(scr, tail_col, (bx, by), (tx, ty), max(1, int(z)))
            # nucleoide
            pygame.draw.circle(scr, (min(255, col[0] + 50), min(255, col[1] + 50),
                                     min(255, col[2] + 50)), (int(px), int(py)), max(1, int(r * 0.3)))
            if b.feign:
                # finta morte: occhi a X come un cadavere
                e = max(1.5, r * 0.25)
                ch, sh = math.cos(b.heading), math.sin(b.heading)
                for side in (-1, 1):
                    ex = px + ch * r * 0.75 - sh * side * r * 0.42
                    ey = py + sh * r * 0.75 + ch * side * r * 0.42
                    pygame.draw.line(scr, (30, 30, 30), (ex - e, ey - e), (ex + e, ey + e), 1)
                    pygame.draw.line(scr, (30, 30, 30), (ex - e, ey + e), (ex + e, ey - e), 1)
                continue
            self._eyes(world, b, px, py, r)
            if b.voice and z >= 0.8:
                # LINGUAGGIO: due archetti davanti; azzurri voce +, viola voce -
                vc = (120, 220, 255) if b.voice > 0 else (230, 120, 255)
                rr = int(r * 2.2)
                rect = pygame.Rect(int(px) - rr, int(py) - rr, 2 * rr, 2 * rr)
                a0 = -b.heading - 0.5
                pygame.draw.arc(scr, vc, rect, a0, a0 + 1.0, 1)
                if abs(b.voice) > 0.6:
                    rect.inflate_ip(int(r * 1.2), int(r * 1.2))
                    pygame.draw.arc(scr, vc, rect, a0, a0 + 1.0, 1)
            if not b.predator and b.alarm >= C.ALARM_MIN:
                # in allarme: alone giallo che pulsa
                pulse = 0.5 + 0.5 * math.sin(world.tick * 0.5 + b.id)
                pygame.draw.circle(scr, (255, 230, 90), (int(px), int(py)),
                                   int(r * (1.9 + 0.3 * pulse)), 1)
            if self.show_senses:
                pygame.draw.circle(scr, (60, 70, 90), (int(px), int(py)),
                                   int(b.genome["sense_radius"] * z), 1)

        if selected is not None and selected.alive:
            # OCCHI del selezionato: 8 raggi colorati secondo quello che vedono
            b = selected
            view = math.sqrt(getattr(b, "eye_r2", C.VEG_VIEW ** 2))
            p0 = S(b.x, b.y)
            for k in range(C.EYE_RAYS):
                a = b.heading + k * 2 * math.pi / C.EYE_RAYS
                kind = b.eye_kind[k]
                if kind < 0:
                    end = view
                    col = (60, 64, 80)
                else:
                    end = view * (1.0 - abs(b.eyes[k] / C.EYE_CODE[list(C.EYE_CODE)[kind]]) + 1 / 3)
                    col = EYE_COLORS[kind]
                q = S(b.x + math.cos(a) * end, b.y + math.sin(a) * end)
                # ATTENZIONE: il raggio su cui è concentrato è più spesso
                pygame.draw.line(scr, col, p0, q, 3 if k == b.focus else 1)
            # MAPPA MENTALE del selezionato: dove ricorda cibo (verde) e acqua (blu);
            # per un aggiratore, il punto dove vuole tagliare la strada (rosso);
            # il PIANO DI VIAGGIO (giallo) e la TRAPPOLA (arancio)
            trap = selected.trap if selected.is_trapper else None
            for mem, col in ((selected.food_mem, (90, 230, 90)), (selected.water_mem, (90, 160, 255)),
                             (selected.aim, (255, 90, 90)), (selected.plan, (255, 230, 120)),
                             (trap, (255, 150, 60))):
                if mem is not None:
                    q = S(mem[0], mem[1])
                    pygame.draw.line(scr, col, p0, q, 1)
                    pygame.draw.circle(scr, col, (int(q[0]), int(q[1])), 6, 1)
        if selected is not None and selected.alive and visible(selected.x, selected.y):
            p = S(selected.x, selected.y)
            p = (int(p[0]), int(p[1]))
            pygame.draw.circle(scr, (255, 255, 255), p, int(selected.radius * 1.8 * z + 4), 1)
            pygame.draw.circle(scr, (90, 110, 150), p, max(2, int(selected.genome["sense_radius"] * z)), 1)
        scr.set_clip(None)

    # --- pannello -----------------------------------------------------------
    # --- mappe dell'ambiente ------------------------------------------------------
    def _overlay_rgb(self, env, kind):
        """Colori (ew, eh, 3) della mappa scelta e modo di fusione."""
        def ramp(v, c0, c1):
            v = np.clip(v, 0, 1)[..., None]
            return np.array(c0, float) + (np.array(c1, float) - np.array(c0, float)) * v
        if kind == "temperatura":
            return ramp(env.temp, (40, 90, 255), (255, 60, 30)), False
        if kind == "pH":
            return ramp(env.ph, (255, 200, 0), (150, 60, 255)), False
        if kind == "tossine":
            return ramp(env.toxin / 5.0, (0, 0, 0), (255, 0, 180)), True
        if kind == "rifiuti":
            return ramp(env.waste / 60.0, (0, 0, 0), (170, 110, 30)), True
        if kind == "fagi":
            return ramp(env.phage / 20.0, (0, 0, 0), (200, 90, 255)), True
        if kind.startswith("colonie"):
            top, val = self._world.colonies.territory()
            if top is None:
                return np.zeros((env.ew, env.eh, 3)), True
            cols = np.array([self._color(c.hue, 1.0) for c in self._world.colonies.list] + [(0, 0, 0)], float)
            v = np.clip(val / 15.0, 0, 1)[..., None] * 0.8
            return cols[top] * v, True
        bio = self._world.bio
        if kind == "ossigeno":
            return ramp(bio.oxygen, (40, 0, 30), (90, 200, 255)), False
        if kind == "acetato":
            return ramp(bio.acetate / 3.0, (0, 0, 0), (255, 170, 60)), True
        if kind == "ferro":
            return ramp(bio.iron, (20, 20, 20), (200, 90, 50)), False
        nat = self._world.natura
        if kind == "azoto":
            return ramp(nat.nitrogen, (30, 20, 0), (120, 230, 255)), False
        if kind == "umidità":
            return ramp(getattr(nat, "moist_now", nat.moisture), (90, 60, 20), (40, 120, 255)), False
        if kind == "sale":
            return ramp(nat.salt, (0, 0, 0), (240, 240, 255)), True
        if kind == "segnali di morte":
            return ramp(bio.necromone / 3.0, (0, 0, 0), (255, 60, 60)), True
        if kind == "quorum":
            return ramp(env.signal / (2 * C.QUORUM_THRESHOLD), (0, 0, 0), (0, 200, 220)), True
        return ramp(env.chemo / C.FOOD_MAX, (0, 0, 0), (60, 255, 90)), True

    def _draw_overlay(self, world):
        env = world.env
        kind = OVERLAYS[self.overlay]
        key = (kind, world.tick // C.ENV_UPDATE_EVERY, id(env))
        self._world = world
        if key != self._ov_key:
            rgb, add = self._overlay_rgb(env, kind)
            self._ov_surf = (pygame.surfarray.make_surface(rgb.astype(np.uint8)), add)
            self._ov_key = key
        surf, add = self._ov_surf
        n, z = C.ENV_CELL, self.zoom
        i0, j0 = max(0, int(self.cam_x // n)), max(0, int(self.cam_y // n))
        i1 = min(env.ew, int((self.cam_x + self.view_w) // n) + 1)
        j1 = min(env.eh, int((self.cam_y + self.view_h) // n) + 1)
        if i1 <= i0 or j1 <= j0:
            return
        part = surf.subsurface((i0, j0, i1 - i0, j1 - j0))
        size = (max(1, int((i1 - i0) * n * z)), max(1, int((j1 - j0) * n * z)))
        if size[0] > 6000 or size[1] > 6000:
            return
        img = pygame.transform.smoothscale(part.convert(), size)
        pos = (int((i0 * n - self.cam_x) * z), int((j0 * n - self.cam_y) * z))
        if add:
            self.screen.blit(img, pos, special_flags=pygame.BLEND_ADD)
        else:
            img.set_alpha(95)
            self.screen.blit(img, pos)
        self._text(f"Mappa: {kind}  (T per cambiare)", 10, 8, (255, 255, 255))

    # --- albero genealogico ---------------------------------------------------------
    def draw_tree(self, world):
        """Albero delle specie vive e dei loro antenati: ogni riga è una specie,
        dalla nascita (sinistra) a oggi o all'estinzione; le linee verticali
        legano ogni specie alla specie madre."""
        tree = world.tree
        nodes = tree.lineage()
        if not nodes:
            return
        scr = self.screen
        box = pygame.Rect(30, 30, C.VIEW_W - 60, C.VIEW_H - 220)
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 225))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        self._text(f"ALBERO DELLE SPECIE  ·  vive {len(tree.alive_species())}  ·  "
                   f"nate {len(tree.species)}  ·  G per chiudere", box.x + 10, box.y + 6, (255, 230, 140))
        # ordine delle righe: visita in profondità dalle radici
        ids = {sp["id"] for sp in nodes}
        children = defaultdict(list)
        roots = []
        for sp in nodes:
            if sp["parent"] in ids:
                children[sp["parent"]].append(sp["id"])
            else:
                roots.append(sp["id"])
        order = []
        stack = list(reversed(roots))
        while stack:
            sid = stack.pop()
            order.append(sid)
            stack.extend(reversed(children[sid]))
        x0, x1 = box.x + 20, box.right - 110
        y0, y1 = box.y + 30, box.bottom - 12
        row = (y1 - y0) / max(1, len(order))
        now = max(1, world.tick)

        def X(t):
            return x0 + (x1 - x0) * t / now
        ypos = {sid: y0 + row * (k + 0.5) for k, sid in enumerate(order)}
        for sid in order:
            sp = tree.species[sid]
            y = ypos[sid]
            if sp["kind"] == "vegetariano":
                col = self._color(sp["hue"], 1.0)
            else:
                col = CANN_BORDER if sp["kind"] == "cannibale" else CARN_COLOR
            end = sp["extinct"] if sp["extinct"] is not None else now
            width = 3 if sp["alive"] else 1
            pygame.draw.line(scr, col, (X(sp["born"]), y), (X(end), y), width)
            if sp["parent"] in ypos:
                pygame.draw.line(scr, (110, 115, 135), (X(sp["born"]), ypos[sp["parent"]]),
                                 (X(sp["born"]), y), 1)
            hy = sp.get("hybrid")
            if hy:
                # IBRIDO: × all'inizio e una linea tratteggiata verso l'altra specie madre
                bx_ = X(sp["born"])
                pygame.draw.line(scr, (255, 180, 220), (bx_ - 4, y - 4), (bx_ + 4, y + 4), 2)
                pygame.draw.line(scr, (255, 180, 220), (bx_ - 4, y + 4), (bx_ + 4, y - 4), 2)
                if hy[1] in ypos:
                    y2 = ypos[hy[1]]
                    for k_ in range(min(y, y2), max(y, y2), 6):
                        pygame.draw.line(scr, (255, 180, 220), (bx_, k_), (bx_, k_ + 3), 1)
            if sp["alive"] and row >= 9:
                self._text(f"S{sid} {sp['alive']}", X(end) + 6, y - 8, col)

    def _draw_walls(self, world):
        n, z = C.FOOD_CELL, self.zoom
        if self._wall_key != world.walls_version:
            rgb = np.zeros((world.gw, world.gh, 3), np.uint8)
            rgb[world.walls] = WALL_COLOR
            surf = pygame.surfarray.make_surface(rgb)
            surf.set_colorkey((0, 0, 0))
            self._wall_surf, self._wall_key = surf, world.walls_version
        i0, j0 = max(0, int(self.cam_x // n)), max(0, int(self.cam_y // n))
        i1 = min(world.gw, int((self.cam_x + self.view_w) // n) + 1)
        j1 = min(world.gh, int((self.cam_y + self.view_h) // n) + 1)
        if i1 <= i0 or j1 <= j0:
            return
        part = self._wall_surf.subsurface((i0, j0, i1 - i0, j1 - j0))
        size = (max(1, int((i1 - i0) * n * z)), max(1, int((j1 - j0) * n * z)))
        if size[0] > 8000 or size[1] > 8000:
            return
        img = pygame.transform.scale(part, size)
        self.screen.blit(img, (int((i0 * n - self.cam_x) * z), int((j0 * n - self.cam_y) * z)))

    # --- messaggi, eventi, pennello ----------------------------------------------------
    def toast(self, text, seconds=3.0):
        self.toast_text = text
        self.toast_until = pygame.time.get_ticks() + int(seconds * 1000)

    def draw_hud(self, world):
        """Messaggio temporaneo, evento in corso e pennello attivo."""
        scr = self.screen
        y = C.VIEW_H - 26
        # NOTTE: la vista si scurisce; orologio e stagione in alto a destra
        bio = world.bio
        dark = int(255 * C.NIGHT_DARK * (1.0 - bio.light))
        if dark > 3 and not getattr(self, "turbo", False):
            if getattr(self, "_night", None) is None or self._night.get_size() != (C.VIEW_W, C.VIEW_H):
                self._night = pygame.Surface((C.VIEW_W, C.VIEW_H))
                self._night.fill((0, 0, 20))
            self._night.set_alpha(dark)
            scr.blit(self._night, (0, 0))
        day = world.tick // C.DAY_LENGTH + 1
        hour = (world.tick % C.DAY_LENGTH) * 24 // C.DAY_LENGTH
        clock = f"giorno {day}  {hour:02d}:00  {bio.season_name()}"
        img = self.font.render(clock, True, (255, 230, 140) if bio.light > 0 else (150, 170, 230))
        scr.blit(img, (C.VIEW_W - img.get_width() - 12, 8))
        # NOTIZIE IN DIRETTA: gli ultimi fatti importanti, sotto l'orologio
        news = [(t_, x_) for t_, x_ in world.colonies.log + world.natura.news
                if world.tick - t_ < C.NEWS_TICKS]
        news.sort(key=lambda e: e[0])
        yy = 30
        for t_, x_ in news[-C.NEWS_KEEP:][::-1]:
            age = (world.tick - t_) / C.NEWS_TICKS
            c_ = int(230 - 120 * age)
            img = self.font.render(x_, True, (c_, c_, int(c_ * 0.85)))
            scr.blit(img, (C.VIEW_W - img.get_width() - 12, yy))
            yy += 18
        if world.event is not None:
            ev = world.event
            txt = f"EVENTO: {ev['nome'].upper()}  ({ev['ticks']} tick)"
            img = self.big.render(txt, True, (255, 200, 90))
            scr.blit(img, ((C.VIEW_W - img.get_width()) // 2, C.VIEW_H - 80))
        if pygame.time.get_ticks() < self.toast_until:
            img = self.font.render(self.toast_text, True, (255, 255, 255))
            box = pygame.Rect(0, 0, img.get_width() + 20, img.get_height() + 10)
            box.center = (C.VIEW_W // 2, C.VIEW_H - 40)
            pygame.draw.rect(scr, (20, 22, 32), box)
            pygame.draw.rect(scr, (110, 116, 140), box, 1)
            scr.blit(img, (box.x + 10, box.y + 5))
        if self.brush:
            mx, my = pygame.mouse.get_pos()
            if mx < C.VIEW_W:
                rad = {1: C.BRUSH_OASIS_RADIUS, 3: C.BRUSH_POND_RADIUS}.get(self.brush, C.BRUSH_RADIUS)
                pygame.draw.circle(scr, (255, 255, 255), (mx, my), max(3, int(rad * self.zoom)), 1)
            self._text(f"Pennello: {BRUSHES[self.brush]}  (0 = nessuno)", 10, y, (255, 230, 140))
        if world.regions:
            c = world.region_counts()
            self._text(f"Regioni  NO {c['reg_NO']}  NE {c['reg_NE']}  SO {c['reg_SO']}  SE {c['reg_SE']}",
                       10, y - 18, (200, 200, 210))
        if self.follow:
            self._text("Segui il batterio (I per smettere)", 10, 30, (255, 230, 140))

    # --- 3) IL CERVELLO DEL BATTERIO SELEZIONATO ------------------------------------
    def draw_brain(self, b):
        """La rete neurale del selezionato: i nodi si accendono (giallo = positivo,
        blu = negativo) e le connessioni mostrano i pesi (verde +, rosso −)."""
        import genome
        if b is None or b.last_x is None:
            return
        scr = self.screen
        box = pygame.Rect(20, 30, 600, C.VIEW_H - 90)
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 230))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        br = b.genome.brain
        self._text(f"CERVELLO di #{b.id}: {int(br.active.sum())} neuroni, {br.size} connessioni"
                   "  ·  B per chiudere", box.x + 10, box.y + 6, (255, 230, 140))
        xs = (box.x + 150, box.x + 330, box.x + 470)
        n_in, n_h = len(genome.INPUTS), genome.N_HID
        y_in = [box.y + 40 + (box.h - 60) * (i + 0.5) / n_in for i in range(n_in)]
        hid = [i for i in range(n_h) if br.active[i]]
        y_h = {i: box.y + 40 + (box.h - 60) * (k + 0.5) / max(1, len(hid)) for k, i in enumerate(hid)}
        n_out = len(genome.OUTPUTS)
        y_out = [box.y + 40 + (box.h - 60) * (k + 0.5) / n_out for k in range(n_out)]

        def col(v):
            v = max(-1.0, min(1.0, float(v)))
            return (int(60 + 195 * max(v, 0)), int(60 + 170 * max(v, 0)), int(60 + 195 * max(-v, 0)))

        def wcol(w):
            k = min(1.0, abs(float(w)) / 3)
            return (int(40 + 200 * k), int(80 + 120 * k), 60) if w > 0 else (int(80 + 170 * k), 50, 50)
        for i in hid:
            for j in range(n_in):
                w = br.e1[i, j]
                if w != 0:
                    pygame.draw.line(scr, wcol(w), (xs[0], y_in[j]), (xs[1], y_h[i]),
                                     1 + int(min(2, abs(w))))
            for k in range(n_out):
                w = br.e2[k, i]
                if w != 0:
                    pygame.draw.line(scr, wcol(w), (xs[1], y_h[i]), (xs[2], y_out[k]),
                                     1 + int(min(2, abs(w))))
        for j, name in enumerate(genome.INPUTS):
            pygame.draw.circle(scr, col(b.last_x[j]), (xs[0], int(y_in[j])), 5)
            self._text(name, box.x + 10, y_in[j] - 8, DIM, self.small)
        for i in hid:
            pygame.draw.circle(scr, col(b.last_h[i]), (xs[1], int(y_h[i])), 9)
        outs = (b.last_turn, b.last_thrust, b.last_sprint * 2 - 1, b.voice)
        for k, name in enumerate(genome.OUTPUTS):
            pygame.draw.circle(scr, col(outs[k]), (xs[2], int(y_out[k])), 10)
            self._text(name, xs[2] + 16, y_out[k] - 8, TEXT)

    # --- 2) FINESTRA DEI GRAFICI STORICI -------------------------------------------------
    def draw_graphs(self, world):
        scr = self.screen
        box = pygame.Rect(20, 20, C.VIEW_W - 40, C.VIEW_H - 200)
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 235))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        rows = list(world.history_full)
        self._text(f"GRAFICI STORICI (ultimi {len(rows)} punti, uno ogni {C.HISTORY_EVERY} tick)"
                   "  ·  H per chiudere", box.x + 10, box.y + 6, (255, 230, 140))
        if len(rows) < 2:
            return
        gw, gh = (box.w - 40) // 2, (box.h - 70) // 2
        cells = [(box.x + 10, box.y + 30), (box.x + 30 + gw, box.y + 30),
                 (box.x + 10, box.y + 50 + gh), (box.x + 30 + gw, box.y + 50 + gh)]
        reg = "reg_NO" in rows[-1]
        plots = [
            ("Popolazione", [("vegetariani", VEG_COLOR), ("carnivori", CARN_COLOR),
                             ("cannibali", CANN_BORDER), ("letargo", POND_EDGE)], None),
            ("Specie vive, vedette, aggiratori" if not reg else "Regioni isolate",
             [("specie_vive", (255, 230, 140)), ("vedette", (240, 240, 240)),
              ("aggiratori", (255, 120, 90))] if not reg else
             [("reg_NO", VEG_COLOR), ("reg_NE", (255, 230, 140)), ("reg_SO", (150, 220, 120)),
              ("reg_SE", (220, 150, 255))], None),
            ("Geni medi (scala 0-1)", [("gene_max_speed", (110, 200, 255)), ("gene_toxin", (255, 0, 180)),
                                       ("gene_resistance", (255, 160, 80)), ("gene_curiosity", (150, 255, 150)),
                                       ("gene_sentinel", (240, 240, 240)), ("gene_camo", (140, 140, 160))], "genes"),
            ("Cibo, cervello medio e indice di intelligenza",
             [("cibo", FOOD_COLOR), ("neuroni_medi", (200, 170, 255)), ("qi", (255, 200, 120))], "each"),
        ]
        for (x, y), (title, series, mode) in zip(cells, plots):
            pygame.draw.rect(scr, (14, 15, 22), (x, y, gw, gh))
            pygame.draw.rect(scr, (50, 54, 70), (x, y, gw, gh), 1)
            self._text(title, x + 6, y + 4, TEXT)
            top = 1.0
            if mode is None:
                top = max(1.0, max(max(float(r.get(k, 0)) for r in rows) for k, _ in series))
            ly = y + 22
            pygame.draw.rect(scr, (14, 15, 22), (x + gw - 176, ly - 2, 172, 16 * len(series) + 4))
            for k, color in series:
                vals = [float(r.get(k, 0)) for r in rows]
                if mode == "genes":
                    lo, hi, _ = C.GENES[k[5:]]
                    vals = [(v - lo) / (hi - lo) for v in vals]
                    m = 1.0
                elif mode == "each":
                    m = max(1e-9, max(vals))
                else:
                    m = top
                pts = [(x + 2 + (gw - 4) * i / (len(vals) - 1), y + gh - 3 - (gh - 30) * v / m)
                       for i, v in enumerate(vals)]
                pygame.draw.lines(scr, color, False, pts, 1)
                label = k.replace("gene_", "")
                self._text(f"{label} {vals[-1]:.2f}" if mode == "genes" else f"{label} {rows[-1].get(k, 0):.0f}",
                           x + gw - 170, ly, color)
                ly += 16
            if mode is None:
                self._text(f"max {top:.0f}", x + 6, y + gh - 20, DIM)
        # eventi accaduti
        if world.event_log:
            t0, t1 = rows[0]["tick"], rows[-1]["tick"]
            for t, name in world.event_log:
                if t0 <= t <= t1:
                    for x, y in cells[:1]:
                        ex = x + 2 + (gw - 4) * (t - t0) / max(1, t1 - t0)
                        pygame.draw.line(scr, (255, 200, 90), (ex, y + 20), (ex, y + gh), 1)
                        self._text(name[:6], ex + 2, y + 20, (255, 200, 90))

    # --- 9) DIARIO DEL BATTERIO SEGUITO ----------------------------------------------
    def draw_diary(self, b):
        if b is None:
            return
        scr = self.screen
        lines = list(b.diary)[-14:]
        box = pygame.Rect(C.VIEW_W - 430, 50, 410, 40 + 17 * max(1, len(lines)))
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 220))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        state = "vivo" if b.alive else f"morto ({b.cause})"
        self._text(f"DIARIO di #{b.id} ({state})", box.x + 10, box.y + 6, (255, 230, 140))
        y = box.y + 26
        for t, txt in lines:
            y = self._text(f"{t:>6}  {txt}"[:52], box.x + 10, y, TEXT)

    def big_text(self, txt, cx, cy, color=(255, 230, 140)):
        img = self.big.render(txt, True, color)
        self.screen.blit(img, (cx - img.get_width() // 2, cy - img.get_height() // 2))

    HELP = [
        ("TAB", "DASHBOARD: grafici, colonie, parametri live"),
        ("F12", "foto della finestra in esportazioni/"),
        ("SPAZIO", "pausa / riprendi"), ("N", "un tick alla volta (in pausa)"),
        ("+ / -", "velocità del tempo"), ("SU / GIÙ", "velocità di movimento dei batteri"),
        ("A D W Z", "sposta la vista (MAIUSC = veloce)"), ("Rotellina, E / Q", "zoom"),
        ("Click sinistro", "seleziona un batterio o aggiunge cibo"), ("Click destro", "nuovo batterio"),
        ("Minimappa", "click per centrare la vista"), ("C", "centra sul selezionato"),
        ("F / S", "mostra cibo / raggi dei sensi"), ("T", "mappe dell'ambiente"),
        ("G", "albero delle specie"), ("K", "salva la colonia"),
        ("L", "carica (premi ancora: salvataggi più vecchi)"), ("H", "finestra dei grafici storici"),
        ("B", "cervello del batterio selezionato"), ("V", "evento ambientale a caso"),
        ("1-5 / 0", "pennelli: oasi, muro, acqua, tossine, gomma / nessuno"),
        ("6 / 7", "allevamento: click su un batterio per premiarlo / punirlo"),
        ("O", "salva il selezionato come campione"), ("P", "arena: i campioni gareggiano"),
        ("X", "divide il campo in 4 regioni isolate"), ("M", "modalità veloce senza disegno"),
        ("J", "esporta i dati in CSV"), ("I", "segui il selezionato e leggi il suo diario"),
        ("U", "suoni accesi / spenti"), ("R", "ricomincia"), ("ESC", "esci"),
    ]

    def draw_arena(self):
        """Classifica dell'arena: i campioni ordinati per punti."""
        scr = self.screen
        res = self.arena_result
        box = pygame.Rect(80, 60, C.VIEW_W - 160, 70 + 24 * min(len(res), 20))
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 240))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        self._text(f"ARENA: {C.ARENA_COPIES} copie per campione, {C.ARENA_TICKS} tick  ·  P per chiudere",
                   box.x + 14, box.y + 10, (255, 230, 140))
        self._text("campione                              vivi  energia  prede  punti",
                   box.x + 14, box.y + 36, DIM)
        for k, r in enumerate(res[:20]):
            col = (255, 230, 140) if k == 0 else TEXT
            self._text(f"{k + 1:2d}. {r['nome'][:32]:32s} {r['vivi']:5d} {r['energia']:8.0f}"
                       f" {r['prede']:6d} {r['punti']:6.0f}", box.x + 14, box.y + 60 + 24 * k, col)

    def draw_help(self):
        scr = self.screen
        box = pygame.Rect(60, 30, C.VIEW_W - 120, C.VIEW_H - 60)
        bg = pygame.Surface(box.size, pygame.SRCALPHA)
        bg.fill((8, 10, 16, 240))
        scr.blit(bg, box.topleft)
        pygame.draw.rect(scr, (90, 96, 120), box, 1)
        self._text("COMANDI  ·  F1 o ? per chiudere", box.x + 14, box.y + 10, (255, 230, 140))
        half = (len(self.HELP) + 1) // 2
        for k, (key, what) in enumerate(self.HELP):
            x = box.x + 14 + (box.w // 2) * (k // half)
            y = box.y + 40 + 22 * (k % half)
            self._text(key, x, y, (255, 230, 140))
            self._text(what, x + 140, y, TEXT)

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
        y = self._text(f"movimento batteri x{move_scale:.1f}   zoom x{self.zoom:.2f}", x, y, DIM)
        y += 6

        s = world.stats()
        y = self._text(f"Popolazione {s['popolazione']}   cibo {s['cibo']:.0f}", x, y, TEXT)
        y = self._text(f"  Vegetariani: {s['vegetariani']}  (allarme {s['in_allarme']})", x, y, VEG_COLOR)
        y = self._text(f"  Carnivori:   {s['carnivori']}", x, y, CARN_COLOR)
        y = self._text(f"    pred {s['predatori']} · sapr {s['saprofagi']} · cann {s['cannibali']}",
                       x, y, CARN_COLOR)
        y = self._text(f"Nascite {s['nascite']}  gen max {s.get('gen_max', 0)}"
                       f"  E media {s.get('energia_media', 0):.0f}", x, y)
        ot, gu = s["oasi_tipo"], s["gusto"]
        y = self._text(f"Oasi Z{ot[0]} P{ot[1]} G{ot[2]}"
                       f"  gusto {gu[0]:.1f}/{gu[1]:.1f}/{gu[2]:.1f}", x, y, (240, 200, 120))
        y = self._text(f"Acqua: assetati {s['assetati']}  letargo {s['letargo']}", x, y, POND_EDGE)
        y = self._text(f"Biofilm {s['biofilm']}  quorum {s['quorum']}  spore {s['spore']}", x, y, (150, 200, 140))
        y = self._text(f"Fagi: infetti {s['infetti']}  geni scambiati {s['geni_scambiati']}", x, y, INFECT_COLOR)
        y = self._text(f"Colonie {s['colonie_vive']}/{s['colonie_totali']} ibridi {s['ibridi']}"
                       f" all {s['alleanze']} guerre {s['guerre']}", x, y, (255, 180, 220))
        y = self._text(f"Protozoi {s['protozoi']} (arrivati {s['protozoi_arrivati']})"
                       f" uccisi {s['protozoi_uccisi']}", x, y, PROTO_EDGE)
        y = self._text(f"  batteri mangiati {s['mangiati_protozoi']} cacciatori {s['cacciatori']}",
                       x, y, PROTO_EDGE)
        y = self._text(f"Bdellovibrio {s['bdellovibrio']} dentro {s['bdelloplasti']}"
                       f"  profagi {s['lisogeni']}", x, y, BDELLO_COLOR)
        y = self._text(f"Fiumi: acqua {s['in_acqua']} anneg {s['annegati']}"
                       f" passati {s['attraversamenti']}", x, y, POND_EDGE)
        y = self._text(f"Specie vive {s['specie_vive']} (nate {s['specie_totali']})  G albero", x, y, (255, 230, 140))
        y = self._text(f"Mente: espl {s['esploratori']} ved {s['vedette']}"
                       f" aggir {s['aggiratori']}", x, y, (200, 170, 255))
        y = self._text(f"  cervello {s['neuroni_medi']:.1f}n {s['connessioni_medie']:.0f}c"
                       f"  bugie {s['falsi_allarmi']}", x, y, (200, 170, 255))
        y = self._text(f"  falchi {s['falchi']} lotte {s['lotte']} agguati {s['catture_agguato']}",
                       x, y, (200, 170, 255))
        qi = "..." if s["qi"] is None else f"{s['qi']:.0f}"
        y = self._text(f"QI colonia {qi}  scambi {s['scambi']} orti {s['orti']}", x, y, (255, 200, 120))
        y = self._text(f"Morti fame {s['morti_fame']}  età {s['morti_vecchiaia']}", x, y)
        y = self._text(f"      pred {s['morti_predati']}  sete {s['morti_sete']}", x, y)
        y = self._text(f"      tossine {s['morti_tossine']} rifiuti {s['morti_rifiuti']}"
                       f" fagi {s['morti_fagi']}", x, y)
        y = self._text(f"Cadaveri:      {s['cadaveri']} (mangiati {s['cadaveri_mangiati']})",
                       x, y, CORPSE_COLOR)
        y += 8
        y = self._graph(world, x, y, C.PANEL_W - 28, 36)
        y += 8

        if selected is not None:
            b = selected
            g = b.genome
            kind = (("SAPROFAGO" if b.scavenger else "PREDATORE")
                    + (" CANNIBALE" if b.cannibal else "")
                    if b.predator else "vegetariano")
            title = f"#{b.id} {kind}" + ("" if b.alive else f" (morto: {b.cause})")
            y = self._text(title, x, y, (255, 255, 255))
            col = world.colonies.list[b.colony] if b.colony < len(world.colonies.list) else None
            if col is not None:
                y = self._text(f" colonia {col.name[:14]} ({col.label})" + (" IBRIDO" if b.hybrid else ""),
                               x, y, self._color(col.hue, 1.0))
            y = self._text(f" gen {b.generation}  età {b.age}/{b.lifespan:.0f}", x, y)
            y = self._text(f" energia {b.energy:.1f}/{b.max_energy:.0f}  acqua {b.water*100:.0f}%", x, y)
            y = self._text(f" raggio {b.radius:.1f}/{g['division_size']:.1f}", x, y)
            y = self._text(f" vel {g['max_speed']:.2f} perc {g['sense_radius']:.0f}"
                           f" eff {g['efficiency']:.2f}", x, y)
            tags = [t for t, on in (("biofilm", b.biofilm), ("quorum", b.quorum),
                                    (f"infetto {b.infected}", b.infected)) if on]
            y = self._text(f" enzimi {g['protease']:.2f}/{g['lipase']:.2f}"
                           f" gusto {b.pref[0]:.1f}/{b.pref[1]:.1f}/{b.pref[2]:.1f}", x, y, (240, 200, 120))
            y = self._text(f" S{b.species} tox {g['toxin']:.2f} res {g['resistance']:.2f}"
                           f" T {g['temp_opt']:.1f} pH {g['ph_opt']:.1f}", x, y)
            br = g.brain
            role = ("vedetta" if b.is_sentinel else "aggiratore" if b.is_flanker else
                    "inseguitore" if b.predator else "")
            role2 = ("falco" if b.is_hawk else "colomba") if not b.predator else (
                "appostato" if b.lurking else "tende trappole" if b.is_trapper else "")
            mind = [t for t, on in ((role, role), (role2, role2), ("esplora", b.explore),
                                    ("ricorda cibo", b.food_mem), ("bugiardo", b.liar),
                                    ("finge di essere morto", b.feign), ("ha un piano", b.plan),
                                    ("cede il posto", b.yield_t), (b.role, b.role),
                                    ("gioca", b.playing),
                                    (f"{len(b.allies or [])} alleati", b.allies),
                                    (f"allevato {b.favored:+d}", b.favored),
                                    ("caccia protozoi", not b.predator and g["hunter"] >= C.HUNTER_MIN),
                                    ("nuotatore", b.swim_power() >= C.SWIM_SAFE),
                                    (f"fiumi passati {b.crossed}", b.crossed),
                                    ("in acqua", b.river_in is not None),
                                    ("persistente", b.persister), ("filamento SOS", b.filament),
                                    ("sciamatore", b.swarmer), ("shock termico", b.heat_shock),
                                    ("CRISPR", b.crispr), ("ibrido lontano", b.hybrid_far),
                                    ("respira" if g["aerobic"] > 0.5 else "fermenta", True),
                                    ("fotosintetico", g["photo"] > 0.5),
                                    (f"riserva {b.reserve:.0f}", b.reserve > 1),
                                    ("Gram+" if g["gram"] >= C.GRAM_POSITIVE else "Gram-", True),
                                    ("capsula", g["capsule"] >= 0.5), ("siringa T6SS", g["t6ss"] >= 0.5),
                                    ("fissa azoto", g["nfix"] >= 0.5), ("profago", b.prophage),
                                    ("fase stazionaria", b.rpos), ("bdelloplasto", b.bdello)) if on]
            tags += mind
            y = self._text(f" cervello {int(br.active.sum())}n {br.size}c cur {g['curiosity']:.2f}"
                           f" camo {g['camo']:.2f}", x, y)
            line = ""
            for t in tags:                       # va a capo se la riga è troppo lunga
                nxt = (line + " · " + t) if line else t
                if len(nxt) > 33 and line:
                    y = self._text(" " + line, x, y, (150, 200, 140))
                    nxt = t
                line = nxt
            if line:
                y = self._text(" " + line, x, y, (150, 200, 140))
            y = self._text(f" AI rot {b.last_turn:+.1f} spinta {b.last_thrust:.1f}"
                           f" voce {b.voice:+.1f}", x, y)
            y = self._text(f" scatto {b.last_sprint:.1f}  sorpresa {b.surprise:.2f}", x, y)
            y = self._text(f" occhi {g['eyesight']:.1f} udito {g['hearing']:.1f} olfatto {g['smell']:.1f}",
                           x, y, (170, 200, 230))
            y = self._text(f" fame {b.hunger:.1f} paura {b.fear:.1f} sazio {b.satiety:.1f}",
                           x, y, (255, 200, 150))
            mode = ("SPORA" if b.spore else
                    f"LETARGO {b.dormant}/{C.DORMANCY_TICKS}" if b.dormant else
                    "BEVE" if b.drinking and b.water < 0.99 else
                    "FERMO (recupera)" if b.resting else
                    "SCATTO" if b.last_sprint > 0.6 else "in movimento")
            y = self._text(f" {mode}" + ("" if b.dormant else f" consumo {b.metabolism():.2f}"), x, y)
            if b.predator:
                state = ("mangia un cadavere" if getattr(b.target, "corpse", False) else
                         "punta un carnivoro" if b.target is not None and b.target.predator else
                         "vede una preda" if b.target is not None else
                         "segue compagno" if b.shared is not None else "esplora")
                y = self._text(f" dieta {b.genome['diet']:.2f} prede {b.kills} branco {b.pack}", x, y)
                y = self._text(f" {state}", x, y)
            y += 6

        help_lines = [
            "TAB dashboard · F1 o ? comandi",
            "SPAZIO pausa · +/- tempo · R reset",
            "K salva · L carica · H grafici",
        ]
        top = C.VIEW_H - len(help_lines) * 17 - 8
        if y > top:
            help_lines = help_lines[(y - top + 16) // 17:]   # poco spazio: meno righe d'aiuto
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
