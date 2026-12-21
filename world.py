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


class Oasis:
    """Una zona di cibo circolare. Il profilo (1 al centro, 0 al bordo) dice
    quanto nutriente può contenere ogni cella."""

    def __init__(self, world, x, y, r, fill):
        self.world = world
        self.x, self.y, self.r = x, y, r
        n = C.FOOD_CELL
        self.i0, self.j0 = max(int((x - r) // n), 0), max(int((y - r) // n), 0)
        self.i1 = min(int((x + r) // n) + 1, world.gw)
        self.j1 = min(int((y + r) // n) + 1, world.gh)
        ii = (np.arange(self.i0, self.i1) + 0.5) * n
        jj = (np.arange(self.j0, self.j1) + 0.5) * n
        d = np.sqrt((ii[:, None] - x) ** 2 + (jj[None, :] - y) ** 2) / r
        self.profile = (np.clip(1 - d * d, 0, 1) ** 0.5 * C.FOOD_MAX).astype(np.float32)
        self.capacity = float(self.profile.sum())
        self.mature = fill >= C.OASIS_MATURE
        self.bacteria = 0
        if fill > 0:
            patch = self.patch()
            np.maximum(patch, self.profile * fill, out=patch)
        self.update_fill()

    def patch(self):
        return self.world.food[self.i0:self.i1, self.j0:self.j1]

    def update_fill(self):
        self.fill = float(np.minimum(self.patch(), self.profile).sum()) / self.capacity

    def grow(self, units):
        """Aggiunge `units` di cibo (unità 10×10), dove c'è più spazio libero."""
        patch = self.patch()
        room = np.maximum(self.profile - patch, 0)
        total = float(room.sum())
        if total <= 0:
            return
        add = min(1.0, units / FOOD_AREA / total)
        patch += room * add


class Corpse:
    """Cadavere: resta sul campo CORPSE_TICKS tick. I carnivori possono
    mangiarlo; quando scade, quel che resta torna nel terreno come nutriente."""
    corpse = True
    predator = False

    def __init__(self, b):
        self.x, self.y, self.radius, self.heading = b.x, b.y, b.radius, b.heading
        self.energy0 = C.CORPSE_ENERGY * b.radius ** 2 + max(b.energy, 0)
        self.energy = self.energy0
        self.ticks = C.CORPSE_TICKS
        self.hue = b.genome["hue"]
        self.was_carnivore = b.predator

    @property
    def alive(self):          # "disponibile come cibo"
        return self.energy > 0.5 and self.ticks > 0


class World:
    VIEW = HASH_CELL  # portata della vista ravvicinata dei predatori
    def __init__(self):
        self.gw = C.WORLD_W // C.FOOD_CELL
        self.gh = C.WORLD_H // C.FOOD_CELL
        self.sw = C.WORLD_W // C.SCENT_CELL
        self.sh = C.WORLD_H // C.SCENT_CELL
        self.reset()

    def reset(self):
        # Il campo è deserto, tranne le oasi
        self.food = np.zeros((self.gw, self.gh), dtype=np.float32)
        self.oases = []
        self.oases_dried = 0
        # la prima oasi è al centro, dove nasce la colonia
        self._new_oasis(C.WORLD_W / 2, C.WORLD_H / 2, fill=1.0, radius=C.OASIS_RADIUS[1])
        while len(self.oases) < C.OASIS_COUNT:
            self._new_oasis(fill=random.uniform(*C.OASIS_START_FILL))
        self.smell_w = C.WORLD_W // C.FOOD_SMELL_CELL
        self.smell_h = C.WORLD_H // C.FOOD_SMELL_CELL
        self._update_food_smell()

        self.move_scale = getattr(self, "move_scale", C.MOVE_SCALE)
        self.food_dirty = True     # il cibo è cambiato fuori dalla ricrescita (click)
        self.bacteria = []
        cx, cy = C.WORLD_W / 2, C.WORLD_H / 2
        for _ in range(C.START_BACTERIA):
            a, d = random.uniform(0, 2 * math.pi), random.uniform(0, 120)
            self.bacteria.append(Bacterium(cx + math.cos(a) * d, cy + math.sin(a) * d))
        self.corpses = []       # cadaveri sul campo (Corpse)
        self.corpses_eaten = 0
        self.cannibalized = 0
        self.tick = 0
        self.carnivores = []
        self.births = 0
        self.deaths = {"fame": 0, "vecchiaia": 0, "predato": 0}
        self.predators_born = 0
        self.history = deque(maxlen=C.HISTORY_LEN)  # (popolazione, cibo totale, predatori)
        self.prey_scent = np.zeros((self.sw, self.sh))
        self.danger_scent = np.zeros((self.sw, self.sh))
        self.cannibal_scent = np.zeros((self.sw, self.sh))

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

    def cannibal_at(self, x, y):
        return float(self.cannibal_scent[self._scent_cell(x, y)])

    def danger_at(self, x, y):
        return float(self.danger_scent[self._scent_cell(x, y)])

    def _update_scents(self):
        prey = np.zeros((self.sw, self.sh))
        danger = np.zeros((self.sw, self.sh))
        cann = np.zeros((self.sw, self.sh))
        for b in self.bacteria:
            c = self._scent_cell(b.x, b.y)
            (danger if b.predator else prey)[c] += b.radius * b.radius
            if b.cannibal:
                cann[c] += b.radius * b.radius
        for g in (prey, danger, cann):
            for _ in range(2):  # l'odore si spande nelle celle vicine
                g[:] = (2 * g + np.roll(g, 1, 0) + np.roll(g, -1, 0)
                        + np.roll(g, 1, 1) + np.roll(g, -1, 1)) / 6.0
        self.prey_scent = np.clip(prey / 8.0, 0, 1)
        self.danger_scent = np.clip(danger / 8.0, 0, 1)
        self.cannibal_scent = np.clip(cann / 8.0, 0, 1)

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

    # --- oasi ---------------------------------------------------------------
    def _new_oasis(self, x=None, y=None, fill=0.0, radius=None, near=None):
        """Crea un'oasi. Senza posizione ne sceglie una a caso che non si
        sovrapponga troppo alle altre; con `near` nasce a una distanza
        OASIS_JUMP da quel punto (un'area diversa ma raggiungibile)."""
        r = radius or random.uniform(*C.OASIS_RADIUS)
        if x is None:
            for _ in range(300):
                if near:
                    a, d = random.uniform(0, 2 * math.pi), random.uniform(*C.OASIS_JUMP)
                    x = min(max(near[0] + math.cos(a) * d, r), C.WORLD_W - r)
                    y = min(max(near[1] + math.sin(a) * d, r), C.WORLD_H - r)
                else:
                    x = random.uniform(r, C.WORLD_W - r)
                    y = random.uniform(r, C.WORLD_H - r)
                if all(math.hypot(x - o.x, y - o.y) > C.OASIS_SPACING * (r + o.r)
                       for o in self.oases):
                    break
        self.oases.append(Oasis(self, x, y, r, fill))

    def _regrow(self):
        """Il cibo ricresce in UN'ALTRA oasi: quella con meno batteri (a parità,
        la più vuota). Le oasi mature svuotate si seccano e rinascono altrove."""
        ox = np.array([o.x for o in self.oases])
        oy = np.array([o.y for o in self.oases])
        orr = np.array([o.r for o in self.oases])
        counts = np.zeros(len(self.oases), dtype=int)
        if self.bacteria:
            bx = np.array([b.x for b in self.bacteria])
            by = np.array([b.y for b in self.bacteria])
            inside = (bx[:, None] - ox) ** 2 + (by[:, None] - oy) ** 2 < orr ** 2
            counts = inside.sum(axis=0)
        for o, n in zip(self.oases, counts):
            o.bacteria = int(n)
            o.update_fill()
            if o.fill >= C.OASIS_MATURE:
                o.mature = True
        # oasi esaurite: si seccano (diventano deserto) e ne nasce una lontano
        for o in [o for o in self.oases if o.mature and o.fill < C.OASIS_DEPLETED]:
            self.oases.remove(o)
            self.oases_dried += 1
            self._new_oasis(near=(o.x, o.y))
        # ricrescita: tutta nell'oasi meno frequentata e più vuota
        target = min(self.oases, key=lambda o: (o.bacteria, o.fill))
        target.grow(C.FOOD_REGROW_TOTAL * C.FOOD_UPDATE_EVERY)
        self.food_dirty = True
        if self.tick % (C.FOOD_UPDATE_EVERY * 4) == 0:
            self._update_food_smell()

    def _update_food_smell(self):
        """Profumo delle oasi: per ogni zona del campo, la direzione in cui c'è
        più cibo (somma delle oasi pesate per cibo / distanza²). Permette ai
        batteri nel deserto di orientarsi verso le oasi (chemiotassi)."""
        cx = (np.arange(self.smell_w) + 0.5) * C.FOOD_SMELL_CELL
        cy = (np.arange(self.smell_h) + 0.5) * C.FOOD_SMELL_CELL
        gx = np.zeros((self.smell_w, self.smell_h))
        gy = np.zeros((self.smell_w, self.smell_h))
        for o in self.oases:
            dx = o.x - cx[:, None]
            dy = o.y - cy[None, :]
            d = np.sqrt(dx * dx + dy * dy) + 1e-6
            w = o.fill * o.capacity / (np.maximum(d, C.FOOD_SMELL_RANGE) ** 2)
            gx += w * dx / d
            gy += w * dy / d
        norm = np.sqrt(gx * gx + gy * gy) + 1e-9
        self.smell_dx, self.smell_dy = gx / norm, gy / norm

    def smell_dir(self, x, y):
        """Direzione (unitaria) verso il cibo più "profumato"."""
        i = min(max(int(x // C.FOOD_SMELL_CELL), 0), self.smell_w - 1)
        j = min(max(int(y // C.FOOD_SMELL_CELL), 0), self.smell_h - 1)
        return self.smell_dx[i, j], self.smell_dy[i, j]

    # --- interazioni tra batteri -------------------------------------------
    def _neighbors_and_push(self):
        grid = defaultdict(list)
        for b in self.bacteria:
            grid[(int(b.x // HASH_CELL), int(b.y // HASH_CELL))].append(b)
        for b in self.bacteria:
            b.neighbors = 0
            b.target = None
            b.target_d2 = HASH_CELL * HASH_CELL
            b.alt, b.alt_d2 = None, HASH_CELL * HASH_CELL   # carnivoro più vicino (per i cannibali)
            b.threat, b.threat_d2 = None, HASH_CELL * HASH_CELL  # carnivoro visto (per i vegetariani)
            b.alarm_from = None
            b.pack = 0
            b.bumped = False
            b.crowd = []
        self._corpse_grid = defaultdict(list)
        for c in self.corpses:
            if c.alive:
                self._corpse_grid[(int(c.x // HASH_CELL), int(c.y // HASH_CELL))].append(c)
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
                    if d2 < C.AVOID_RADIUS ** 2:
                        a.crowd.append(b)
                    if a.predator and not b.predator and d2 < a.target_d2:
                        a.target, a.target_d2 = b, d2   # preda più vicina
                    elif a.cannibal and b.predator and d2 < a.alt_d2:
                        a.alt, a.alt_d2 = b, d2         # carnivoro più vicino
                    if not a.predator and b.predator and d2 < a.threat_d2:
                        a.threat, a.threat_d2 = b, d2   # un vegetariano vede un carnivoro
                    if a.predator and b.predator and d2 < C.PACK_RADIUS ** 2:
                        a.pack += 1
                    # raggio d'ingombro: la forma a bastoncello è lunga 1.5 raggi
                    min_d = (a.radius + b.radius) * C.BODY_SCALE
                    if d2 < min_d * min_d and a.can_eat(b):
                        self._meal(a, a.devour(b))   # PREDAZIONE
                        continue
                    if d2 < min_d * min_d and b.alive:
                        # URTO: niente sovrapposizioni. Ognuno si sposta di metà
                        # della sovrapposizione (l'altro fa lo stesso dal suo lato)
                        # e gira in una direzione casuale, lontano dall'altro.
                        if d2 < 1e-6:
                            ang = random.uniform(0, 2 * math.pi)
                            dx, dy, d = math.cos(ang), math.sin(ang), 1.0
                            push = min_d * 0.5
                        else:
                            d = math.sqrt(d2)
                            push = (min_d - d) / d * C.PUSH_STRENGTH * 0.5
                        a.x -= dx * push
                        a.y -= dy * push
                        # toglie la parte di velocità diretta contro l'altro
                        ux, uy = dx / d, dy / d
                        vn = a.vx * ux + a.vy * uy
                        if vn > 0:
                            a.vx -= vn * ux
                            a.vy -= vn * uy
                        a.bumped = True
        # dopo gli urti ognuno sceglie la direzione PIÙ LIBERA (traffico che defluisce)
        for a in self.bacteria:
            if a.bumped:
                a.heading = self._free_direction(a)

    def _free_direction(self, a):
        """Prova AVOID_DIRECTIONS direzioni e sceglie quella con meno ingombro:
        ogni vicino "pesa" di più se è vicino e se sta proprio in quella
        direzione; anche i bordi del campo contano come ostacoli. A parità,
        preferisce la direzione più simile a quella attuale."""
        best, best_cost = a.heading, float("inf")
        n = C.AVOID_DIRECTIONS
        obstacles = []
        for b in a.crowd:
            dx, dy = b.x - a.x, b.y - a.y
            d = math.sqrt(dx * dx + dy * dy) + 1e-6
            gap = max(d - (a.radius + b.radius) * C.BODY_SCALE, 0.0)
            obstacles.append((dx / d, dy / d, 1.0 / (1.0 + gap)))
        m = C.AVOID_RADIUS
        if a.x < m: obstacles.append((-1.0, 0.0, 1.0 / (1.0 + a.x)))
        if a.x > C.WORLD_W - m: obstacles.append((1.0, 0.0, 1.0 / (1.0 + C.WORLD_W - a.x)))
        if a.y < m: obstacles.append((0.0, -1.0, 1.0 / (1.0 + a.y)))
        if a.y > C.WORLD_H - m: obstacles.append((0.0, 1.0, 1.0 / (1.0 + C.WORLD_H - a.y)))
        for k in range(n):
            ang = a.heading + 2 * math.pi * k / n
            cx, cy = math.cos(ang), math.sin(ang)
            cost = 0.0
            for ox, oy, w in obstacles:
                c = cx * ox + cy * oy           # quanto l'ostacolo è "davanti"
                if c > 0:
                    cost += w * c * c
            cost += C.AVOID_KEEP_HEADING * (1 - math.cos(ang - a.heading)) / 2
            cost += random.random() * 1e-3       # rompe le parità
            if cost < best_cost:
                best, best_cost = ang, cost
        return best

    def _carnivores_and_corpses(self):
        """Ogni carnivoro sceglie il bersaglio secondo la sua dieta: i predatori
        preferiscono le prede vive, i saprofagi i cadaveri. Chi tocca un
        cadavere ne mangia un pezzo. I cannibali puntano un altro carnivoro
        solo se non vedono prede vegetariane (priorità ai vegetariani)."""
        for a in self.bacteria:
            if not a.predator or not a.alive:
                continue
            if a.cannibal and a.target is None and a.alt is not None and a.alt.alive:
                a.target, a.target_d2 = a.alt, a.alt_d2
            gx, gy = int(a.x // HASH_CELL), int(a.y // HASH_CELL)
            best, best_d2 = None, HASH_CELL * HASH_CELL
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for c in self._corpse_grid.get((gx + dx, gy + dy), ()):
                        if not c.alive:
                            continue
                        d2 = (c.x - a.x) ** 2 + (c.y - a.y) ** 2
                        reach = (a.radius + c.radius) * C.BODY_SCALE
                        if d2 < reach * reach:
                            a.scavenge(c)          # mangia il cadavere
                        if d2 < best_d2:
                            best, best_d2 = c, d2
            if best is None:
                continue
            prey = a.target
            # preferenza: il saprofago va al cadavere, il predatore alla preda;
            # se c'è solo uno dei due, va a quello
            if prey is None or (a.scavenger and best is not None):
                a.target, a.target_d2 = best, best_d2

    # --- intelligenza dei carnivori -----------------------------------------
    def _carnivore_radio(self):
        """RICHIAMO DEI CARNIVORI. Chi vede una preda la segnala ai compagni
        entro COMM_RADIUS; chi riceve il richiamo lo ripete ai suoi vicini
        (fino a CALL_HOPS passaggi), così tutto il branco converge sulla preda."""
        carn = [b for b in self.bacteria if b.predator]
        self.carnivores = carn
        R = C.COMM_RADIUS
        r2 = R * R
        grid = defaultdict(list)   # messaggi (mittente, bersaglio, passaggi), in celle grandi R
        for b in carn:
            if b.target is not None:
                grid[(int(b.x // R), int(b.y // R))].append((b, b.target, 0))
            elif (b.shared is not None and b.shared.alive and b.hops < C.CALL_HOPS):
                grid[(int(b.x // R), int(b.y // R))].append((b, b.shared, b.hops + 1))
        for c in carn:
            c.shared = c.informer = None
            c.hops = 0
            if c.target is not None:
                continue
            best = None   # punteggio del messaggio migliore
            gx, gy = int(c.x // R), int(c.y // R)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s, t, hops in grid.get((gx + dx, gy + dy), ()):
                        if s is c or not t.alive:
                            continue
                        if t.predator and not c.cannibal:
                            continue  # un carnivoro normale non insegue altri carnivori
                        d2 = (s.x - c.x) ** 2 + (s.y - c.y) ** 2
                        if d2 > r2:
                            continue
                        is_veg = not t.predator and not getattr(t, "corpse", False)
                        # i cannibali preferiscono una preda vegetariana; a parità
                        # vince il messaggio più diretto e il compagno più vicino
                        score = (is_veg and c.cannibal, -(d2 + hops * r2))
                        if best is None or score > best:
                            best = score
                            c.shared, c.informer, c.hops = t, s, hops

    def _vegetarian_alarm(self):
        """ALLARME DEI VEGETARIANI. Chi vede un carnivoro (entro la vista) dà
        l'allarme; i compagni entro ALARM_RADIUS lo ricevono un po' più debole e
        lo ripetono al tick dopo: l'allarme si propaga a ondate nella colonia.
        Ogni allarmato sa da che parte sta il pericolo e fugge dalla parte opposta."""
        R = C.ALARM_RADIUS
        r2 = R * R
        grid = defaultdict(list)
        for v in self.bacteria:
            if v.predator:
                continue
            if v.threat is not None:
                v.alarm, v.alarm_x, v.alarm_y = 1.0, v.threat.x, v.threat.y
            else:
                v.alarm *= C.ALARM_FADE      # l'allarme si spegne piano piano
            if v.alarm >= C.ALARM_MIN:
                grid[(int(v.x // R), int(v.y // R))].append((v, v.alarm, v.alarm_x, v.alarm_y))
        for v in self.bacteria:
            if v.predator or v.threat is not None:
                continue
            gx, gy = int(v.x // R), int(v.y // R)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s, a, ax, ay in grid.get((gx + dx, gy + dy), ()):
                        if s is v:
                            continue
                        heard = a * C.ALARM_RELAY
                        if heard > v.alarm and (s.x - v.x) ** 2 + (s.y - v.y) ** 2 < r2:
                            v.alarm, v.alarm_x, v.alarm_y = heard, ax, ay
                            v.alarm_from = s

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
        self._carnivores_and_corpses()
        self._carnivore_radio()
        self._vegetarian_alarm()

        survivors = []
        population = len(self.bacteria)
        for b in self.bacteria:
            if not b.alive:
                self._on_death(b)
                population -= 1
            elif b.can_divide() and population < C.MAX_BACTERIA:
                starving = self.food_at(b.x, b.y) < C.STARVATION_FOOD
                hard = b.predator and self.prey_at(b.x, b.y) < C.CANNIBAL_PREY_SCARCE
                daughters = b.divide(starving, hard)
                self.predators_born += sum(1 for d in daughters if d.predator and not b.predator)
                survivors.extend(daughters)
                self.births += 2
                population += 1
            else:
                survivors.append(b)
        self.bacteria = survivors

        if self.tick % C.FOOD_UPDATE_EVERY == 0:
            self._regrow()
        self._age_corpses()
        if self.tick % C.HISTORY_EVERY == 0:
            self.history.append((len(self.bacteria), float(self.food.sum()) * FOOD_AREA,
                                 sum(1 for b in self.bacteria if b.predator)))

    def _on_death(self, b):
        self.deaths[b.cause] = self.deaths.get(b.cause, 0) + 1
        if b.cause == "predato" and b.predator:
            self.cannibalized += 1
        if b.cause == "predato":
            return  # mangiato: niente cadavere, l'energia è andata al predatore
        self.corpses.append(Corpse(b))

    def _age_corpses(self):
        keep = []
        for c in self.corpses:
            c.ticks -= 1
            if c.energy <= 0.5:
                self.corpses_eaten += 1          # mangiato tutto dai saprofagi
            elif c.ticks <= 0:
                self._decompose(c)               # scaduto: torna nutriente
            else:
                keep.append(c)
        self.corpses = keep

    def _decompose(self, c):
        # riciclo: quel che resta del corpo torna nutriente nelle celle intorno
        b = c
        nutrient = C.DEATH_RECYCLE * b.radius * b.radius / 20.0 * (c.energy / c.energy0)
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

    def bacterium_at(self, x, y, tolerance=12.0):
        best, best_d = None, tolerance ** 2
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
             "predatori": sum(1 for b in self.bacteria if b.predator and not b.scavenger),
             "saprofagi": sum(1 for b in self.bacteria if b.scavenger),
             "cannibali": sum(1 for b in self.bacteria if b.cannibal),
             "in_allarme": sum(1 for b in self.bacteria if not b.predator and b.alarm >= C.ALARM_MIN),
             "carnivori_mangiati": self.cannibalized,
             "cadaveri": len(self.corpses),
             "cadaveri_mangiati": self.corpses_eaten,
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
