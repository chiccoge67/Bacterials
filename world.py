"""Il mondo: terreno di coltura (nutrienti), popolazione, interazioni, statistiche."""
import math
import random
from collections import defaultdict, deque

import numpy as np

import config as C
from bacterium import Bacterium
from genome import think_all

FOOD_AREA = (C.FOOD_CELL / 10.0) ** 2  # una cella contiene FOOD_AREA "unità 10×10" di nutriente
HASH_CELL = 48  # lato delle celle per la ricerca dei vicini (= portata della vista dei predatori)


class World:
    VIEW = HASH_CELL  # portata della vista ravvicinata dei predatori
    def __init__(self):
        self.gw = C.WORLD_W // C.FOOD_CELL
        self.gh = C.WORLD_H // C.FOOD_CELL
        self.sw = C.WORLD_W // C.SCENT_CELL
        self.sh = C.WORLD_H // C.SCENT_CELL
        self.reset()

    def reset(self):
        # Nutrienti: macchie irregolari, così il cibo non è uniforme
        noise = np.random.rand(self.gw // 8 + 1, self.gh // 8 + 1)
        for _ in range(3):
            noise = (noise + np.roll(noise, 1, 0) + np.roll(noise, -1, 0)
                     + np.roll(noise, 1, 1) + np.roll(noise, -1, 1)) / 5.0
        noise = np.kron(noise, np.ones((8, 8)))[:self.gw, :self.gh]   # macchie grandi
        fine = np.random.rand(self.gw, self.gh)
        for _ in range(3):
            fine = (fine + np.roll(fine, 1, 0) + np.roll(fine, -1, 0)
                    + np.roll(fine, 1, 1) + np.roll(fine, -1, 1)) / 5.0
        noise = noise * 0.7 + fine * 0.3
        noise = (noise - noise.min()) / (noise.max() - noise.min() + 1e-9)
        self.food = np.clip(noise * 2 * C.FOOD_INITIAL, 0, C.FOOD_MAX).astype(np.float32)

        self.move_scale = getattr(self, "move_scale", C.MOVE_SCALE)
        self.food_dirty = True     # il cibo è cambiato fuori dalla ricrescita (click)
        self.bacteria = []
        cx, cy = C.WORLD_W / 2, C.WORLD_H / 2
        for _ in range(C.START_BACTERIA):
            a, d = random.uniform(0, 2 * math.pi), random.uniform(0, 120)
            self.bacteria.append(Bacterium(cx + math.cos(a) * d, cy + math.sin(a) * d))
        self.corpses = []       # (x, y, radius, ticks rimasti)
        self.tick = 0
        self.carnivores = []
        self.births = 0
        self.deaths = {"fame": 0, "vecchiaia": 0, "predato": 0}
        self.predators_born = 0
        self.history = deque(maxlen=C.HISTORY_LEN)  # (popolazione, cibo totale, predatori)
        self.prey_scent = np.zeros((self.sw, self.sh))
        self.danger_scent = np.zeros((self.sw, self.sh))

    # --- cibo ---------------------------------------------------------------
    def _cell(self, x, y):
        i = int(x // C.FOOD_CELL)
        j = int(y // C.FOOD_CELL)
        return min(max(i, 0), self.gw - 1), min(max(j, 0), self.gh - 1)

    def food_at(self, x, y):
        return float(self.food[self._cell(x, y)])

    # --- odori: prede e predatori ------------------------------------------
    def _scent_cell(self, x, y):
        i = int(x // C.SCENT_CELL)
        j = int(y // C.SCENT_CELL)
        return min(max(i, 0), self.sw - 1), min(max(j, 0), self.sh - 1)

    def prey_at(self, x, y):
        return float(self.prey_scent[self._scent_cell(x, y)])

    def danger_at(self, x, y):
        return float(self.danger_scent[self._scent_cell(x, y)])

    def _update_scents(self):
        prey = np.zeros((self.sw, self.sh))
        danger = np.zeros((self.sw, self.sh))
        for b in self.bacteria:
            (danger if b.predator else prey)[self._scent_cell(b.x, b.y)] += b.radius * b.radius
        for g in (prey, danger):
            for _ in range(2):  # l'odore si spande nelle celle vicine
                g[:] = (2 * g + np.roll(g, 1, 0) + np.roll(g, -1, 0)
                        + np.roll(g, 1, 1) + np.roll(g, -1, 1)) / 6.0
        self.prey_scent = np.clip(prey / 8.0, 0, 1)
        self.danger_scent = np.clip(danger / 8.0, 0, 1)

    def eat(self, x, y, amount):
        c = self._cell(x, y)
        taken = min(amount, float(self.food[c]) * FOOD_AREA)
        self.food[c] -= taken / FOOD_AREA
        return taken

    def add_food(self, x, y, amount=C.FOOD_CLICK_AMOUNT, radius=C.FOOD_CLICK_RADIUS):
        ci, cj = self._cell(x, y)
        i0, i1 = max(ci - radius, 0), min(ci + radius + 1, self.gw)
        j0, j1 = max(cj - radius, 0), min(cj + radius + 1, self.gh)
        ii, jj = np.ogrid[i0:i1, j0:j1]
        d = np.sqrt((ii - ci) ** 2 + (jj - cj) ** 2)
        patch = self.food[i0:i1, j0:j1]
        patch += (amount * np.clip(1 - d / (radius + 1), 0, 1) * (d <= radius)).astype(np.float32)
        np.clip(patch, 0, C.FOOD_MAX, out=patch)
        self.food_dirty = True

    def _regrow(self):
        f = self.food
        k = C.FOOD_UPDATE_EVERY   # passo multiplo: stessi tassi per tick
        # crescita logistica + seme spontaneo
        f += k * (C.FOOD_REGROW * 4 * f * (1 - f / C.FOOD_MAX) + C.FOOD_SEED)
        # diffusione verso le celle vicine
        if C.FOOD_DIFFUSION > 0:
            avg = (np.roll(f, 1, 0) + np.roll(f, -1, 0)
                   + np.roll(f, 1, 1) + np.roll(f, -1, 1)) * 0.25
            f += min(0.24, k * C.FOOD_DIFFUSION) * (avg - f)
        np.clip(f, 0, C.FOOD_MAX, out=f)

    # --- interazioni tra batteri -------------------------------------------
    def _neighbors_and_push(self):
        grid = defaultdict(list)
        for b in self.bacteria:
            grid[(int(b.x // HASH_CELL), int(b.y // HASH_CELL))].append(b)
        for b in self.bacteria:
            b.neighbors = 0
            b.target = None
            b.target_d2 = HASH_CELL * HASH_CELL
            b.pack = 0
        for (gx, gy), cell in grid.items():
            near = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    near.extend(grid.get((gx + dx, gy + dy), ()))
            for a in cell:
                for b in near:
                    if b is a:
                        continue
                    dx, dy = b.x - a.x, b.y - a.y
                    d2 = dx * dx + dy * dy
                    if d2 < 30 * 30:
                        a.neighbors += 1
                    if a.predator and not b.predator and d2 < a.target_d2:
                        a.target, a.target_d2 = b, d2   # preda più vicina
                    if a.predator and b.predator and d2 < C.PACK_RADIUS ** 2:
                        a.pack += 1
                    min_d = a.radius + b.radius
                    if d2 < min_d * min_d and a.can_eat(b):
                        self._meal(a, a.devour(b))   # PREDAZIONE
                        continue
                    if d2 < min_d * min_d and d2 > 1e-6 and b.alive:
                        d = math.sqrt(d2)
                        push = (min_d - d) / d * C.PUSH_STRENGTH * 0.5
                        a.x -= dx * push
                        a.y -= dy * push

    # --- intelligenza dei carnivori -----------------------------------------
    def _carnivore_radio(self):
        """I carnivori che vedono una preda la segnalano ai compagni entro
        COMM_RADIUS: chi non vede nulla si dirige verso la preda segnalata."""
        carn = [b for b in self.bacteria if b.predator]
        self.carnivores = carn
        scouts = [b for b in carn if b.target is not None]
        r2 = C.COMM_RADIUS ** 2
        for c in carn:
            c.shared = c.informer = None
            if c.target is not None:
                continue
            best = r2
            for s in scouts:
                d2 = (s.x - c.x) ** 2 + (s.y - c.y) ** 2
                if d2 < best:
                    best, c.shared, c.informer = d2, s.target, s

    def _meal(self, hunter, gain):
        """Il cacciatore tiene una parte del pasto e divide il resto con i
        compagni in contatto radio (cooperazione)."""
        r2 = C.COMM_RADIUS ** 2
        mates = [c for c in self.carnivores if c is not hunter and c.alive
                 and (c.x - hunter.x) ** 2 + (c.y - hunter.y) ** 2 < r2]
        if mates:
            share = gain * C.PACK_SHARE
            hunter.feed(gain - share)
            for m in mates:
                m.feed(share / len(mates))
        else:
            hunter.feed(gain)

    # --- un passo di simulazione -------------------------------------------
    def step(self):
        self.tick += 1
        if self.tick % 4 == 1 or self.tick == 1:
            self._update_scents()   # gli odori cambiano lentamente
        if self.bacteria:
            # 1) tutti percepiscono, 2) tutti i cervelli pensano insieme, 3) tutti agiscono
            X = np.array([b.sense(self) for b in self.bacteria])
            decisions = think_all([b.genome.brain for b in self.bacteria], X).tolist()
            for b, d in zip(self.bacteria, decisions):
                b.step(self, d)
        self._neighbors_and_push()
        self._carnivore_radio()

        survivors = []
        population = len(self.bacteria)
        for b in self.bacteria:
            if not b.alive:
                self._on_death(b)
                population -= 1
            elif b.can_divide() and population < C.MAX_BACTERIA:
                starving = self.food_at(b.x, b.y) < C.STARVATION_FOOD
                daughters = b.divide(starving)
                self.predators_born += sum(1 for d in daughters if d.predator and not b.predator)
                survivors.extend(daughters)
                self.births += 2
                population += 1
            else:
                survivors.append(b)
        self.bacteria = survivors

        if self.tick % C.FOOD_UPDATE_EVERY == 0:
            self._regrow()
        self.corpses = [(x, y, r, t - 1) for (x, y, r, t) in self.corpses if t > 1]
        if self.tick % C.HISTORY_EVERY == 0:
            self.history.append((len(self.bacteria), float(self.food.sum()) * FOOD_AREA,
                                 sum(1 for b in self.bacteria if b.predator)))

    def _on_death(self, b):
        self.deaths[b.cause] = self.deaths.get(b.cause, 0) + 1
        if b.cause == "predato":
            return  # mangiato: niente cadavere, l'energia è andata al predatore
        self.corpses.append((b.x, b.y, b.radius, C.CORPSE_TICKS))
        # riciclo: il corpo torna nutriente nelle celle intorno
        nutrient = C.DEATH_RECYCLE * b.radius * b.radius / 20.0
        ci, cj = self._cell(b.x, b.y)
        i0, i1 = max(ci - 1, 0), min(ci + 2, self.gw)
        j0, j1 = max(cj - 1, 0), min(cj + 2, self.gh)
        n = (i1 - i0) * (j1 - j0)
        self.food[i0:i1, j0:j1] += nutrient / n / FOOD_AREA
        np.clip(self.food[i0:i1, j0:j1], 0, C.FOOD_MAX, out=self.food[i0:i1, j0:j1])

    # --- utilità ------------------------------------------------------------
    def spawn(self, x, y):
        if len(self.bacteria) < C.MAX_BACTERIA:
            self.bacteria.append(Bacterium(x, y))

    def bacterium_at(self, x, y):
        best, best_d = None, 12.0 ** 2
        for b in self.bacteria:
            d = (b.x - x) ** 2 + (b.y - y) ** 2
            if d < max(best_d, b.radius ** 2):
                best, best_d = b, d
        return best

    def stats(self):
        n = len(self.bacteria)
        s = {"popolazione": n, "tick": self.tick, "nascite": self.births,
             "morti_fame": self.deaths.get("fame", 0),
             "morti_vecchiaia": self.deaths.get("vecchiaia", 0),
             "morti_predati": self.deaths.get("predato", 0),
             "carnivori": sum(1 for b in self.bacteria if b.predator),
             "vegetariani": sum(1 for b in self.bacteria if not b.predator),
             "a_riposo": sum(1 for b in self.bacteria if b.resting),
             "carnivori_nati": self.predators_born,
             "cibo": float(self.food.sum()) * FOOD_AREA}
        if n:
            s["gen_max"] = max(b.generation for b in self.bacteria)
            s["energia_media"] = sum(b.energy for b in self.bacteria) / n
            for name in C.GENES:
                if name != "hue":
                    s[name] = sum(b.genome[name] for b in self.bacteria) / n
        return s
