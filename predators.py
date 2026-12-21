"""PREDATORI ESTERNI: i protozoi (amebe).

Sono cellule molto più grandi dei batteri che arrivano dall'esterno del campo
e li inghiottono (fagocitosi), come fanno le amebe e i ciliati nel suolo e
nell'acqua. Si muovono lenti verso dove ci sono più batteri, si dividono quando
hanno mangiato abbastanza e muoiono di fame o di vecchiaia.

Difese dei batteri:
  - chi vede un protozoo dà l'allarme (passaparola come per i carnivori);
  - il biofilm è troppo compatto: spesso il morso fallisce;
  - i CACCIATORI DI PROTOZOI (gene hunter sopra HUNTER_MIN) puntano i protozoi,
    li avvelenano a contatto e ne mangiano l'energia; se vengono inghiottiti
    spesso sopravvivono dentro il protozoo, lo uccidono da dentro e ne escono
    moltiplicati (come Legionella dentro le amebe).
"""
import math

import numpy as np
import random
from collections import defaultdict

import config as C

_next = [1]


class Protozoan:
    speed_k = 1.0       # NATURA: velocità che evolve (corsa agli armamenti)
    small_k = 1.0       # NATURA: quanto preferisce le prede piccole (evolve)
    def __init__(self, x, y, energy=C.PROTO_ENERGY, heading=None):
        self.id = _next[0]
        _next[0] += 1
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.heading = random.uniform(0, 2 * math.pi) if heading is None else heading
        self.energy = energy
        self.age = 0
        self.digest = 0
        self.alive = True
        self.infected = 0          # tick da quando un cacciatore è dentro (0 = sano)
        self.guest = None          # il cacciatore che lo sta uccidendo da dentro
        self.eaten = 0
        self.phase = random.uniform(0, 6.3)   # per disegnare gli pseudopodi
        self.hit = False           # colpito dai cacciatori
        self.goal = None           # zona abitata verso cui si dirige
        self.cyst = False          # CISTI: chiuso in attesa di tempi migliori

    @property
    def radius(self):
        lo, hi = C.PROTO_RADIUS
        f = max(0.0, min(1.0, (self.energy - C.PROTO_ENERGY * 0.5) / (C.PROTO_DIVIDE - C.PROTO_ENERGY * 0.5)))
        return lo + (hi - lo) * f


class Protozoa:
    def __init__(self, world):
        self.world = world
        self.list = []
        self.arrived = 0
        self.killed_by_hunters = 0
        self.bacteria_eaten = 0
        self.next_arrival = C.PROTO_FIRST

    def _arrive(self, n):
        """Arrivano dal bordo del campo, vicino alle zone abitate."""
        w = self.world
        # arrivano in zone diverse: ognuno vicino a una colonia diversa
        by_col = {}
        for b in w.bacteria:
            by_col.setdefault(b.colony, []).append(b)
        cols = list(by_col)
        random.shuffle(cols)
        for k in range(n):
            if w.bacteria:
                b = random.choice(by_col[cols[k % len(cols)]])
                tx, ty = b.x, b.y
            else:
                tx, ty = C.WORLD_W / 2, C.WORLD_H / 2
            # parte a PROTO_ARRIVE_DIST px dal bersaglio, in una direzione a caso
            a = random.uniform(0, 2 * math.pi)
            x = min(max(tx + math.cos(a) * C.PROTO_ARRIVE_DIST, 50), C.WORLD_W - 50)
            y = min(max(ty + math.sin(a) * C.PROTO_ARRIVE_DIST, 50), C.WORLD_H - 50)
            p = Protozoan(x, y, heading=math.atan2(ty - y, tx - x))
            p.goal = (tx, ty)
            self.list.append(p)
            self.arrived += 1
        w.colonies._note(f"arrivano {n} protozoi dall'esterno")

    def _smell(self):
        """CACCIATORI: fiutano i protozoi da lontano e partono verso il più vicino."""
        w = self.world
        if not self.list:
            return
        hs = [b for b in w.bacteria if not b.predator and not b.dormant and b.hunt_t == 0
              and b.genome["hunter"] >= C.HUNTER_MIN and b.energy > C.HUNTER_SMELL_ENERGY * b.max_energy]
        if not hs:
            return
        px = np.array([p.x for p in self.list])
        py = np.array([p.y for p in self.list])
        hx = np.array([b.x for b in hs])
        hy = np.array([b.y for b in hs])
        d2 = (hx[:, None] - px[None, :]) ** 2 + (hy[:, None] - py[None, :]) ** 2
        near = d2.argmin(axis=1)
        dmin = d2[np.arange(len(hs)), near]
        for b, j, d in zip(hs, near, dmin):
            if d < C.HUNTER_SMELL ** 2:
                b.hunt_x, b.hunt_y, b.hunt_t = px[j], py[j], C.HUNTER_SMELL_EVERY + 1

    def step(self):
        w = self.world
        if w.tick % C.HUNTER_SMELL_EVERY == 0:
            self._smell()
        if w.tick >= self.next_arrival and not getattr(w, "arena", False):
            if w.tick == C.PROTO_FIRST or self.next_arrival == C.PROTO_FIRST:
                self._arrive(C.PROTO_START)
            elif len(self.list) < C.PROTO_MIN:
                self._arrive(C.PROTO_ARRIVE_N)
            self.next_arrival = w.tick + C.PROTO_ARRIVE
        if not self.list:
            return
        cell = C.PROTO_VIEW
        grid = defaultdict(list)
        for b in w.bacteria:
            if b.alive:
                grid[(int(b.x // cell), int(b.y // cell))].append(b)
        born = []
        hv2 = C.HUNTER_VIEW ** 2
        for p in self.list:
            p.age += 1
            if p.digest:
                p.digest -= 1
            gx, gy = int(p.x // cell), int(p.y // cell)
            near = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    near.extend(grid.get((gx + dx, gy + dy), ()))
            r = p.radius
            best, best_d = None, C.PROTO_VIEW ** 2
            for b in near:
                if not b.alive:
                    continue
                dx, dy = b.x - p.x, b.y - p.y
                d2 = dx * dx + dy * dy
                hunter = not b.predator and b.genome["hunter"] >= C.HUNTER_MIN
                if hunter and d2 < hv2 and not b.dormant:
                    # il cacciatore punta il protozoo
                    b.heading = math.atan2(-dy, -dx)
                    b.hunt_x, b.hunt_y, b.hunt_t = p.x, p.y, C.HUNTER_CHASE_TICKS
                elif d2 < C.PROTO_VIEW ** 2 and not b.predator and not b.dormant:
                    # gli altri danno l'allarme e scappano
                    if b.alarm < C.PROTO_ALARM:
                        b.alarm, b.alarm_hops = C.PROTO_ALARM, 0
                        b.alarm_x, b.alarm_y = p.x, p.y
                        b.alarm_origin = b.id
                reach = r + b.radius
                if d2 < reach * reach:
                    if hunter:
                        # CACCIATORE a contatto: avvelena e mangia
                        dmg = C.HUNTER_DAMAGE * b.genome["hunter"]
                        p.energy -= dmg
                        p.hit = True
                        b.energy = min(b.max_energy, b.energy + dmg * C.HUNTER_GAIN)
                    if p.digest == 0:
                        self._bite(p, b, hunter)
                elif not (hunter and p.infected):
                    # PASCOLO SELETTIVO: preferisce le prede piccole
                    score = (d2 * (b.radius / C.GRAZE_SMALL) ** p.small_k
                             * (1.0 + C.PROTO_TOXIC * b.genome["toxin"]))       # prede velenose
                    if score < best_d:
                        best, best_d = b, score
            # CISTI: affamato si chiude e aspetta; si riapre se sente prede
            ti, tj = w.env.cell(p.x, p.y)
            cold = w.env.temp[ti, tj] < C.PROTO_COLD_CYST           # cisti anche col freddo
            if p.cyst:
                p.energy -= C.PROTO_METABOLISM * C.CYST_METAB
                if best is not None and not cold:
                    p.cyst = False
                elif p.energy <= 0:
                    self._die(p)
                continue
            if (p.energy < C.CYST_ENERGY and best is None and p.age > 200) or cold:
                p.cyst = True
                continue
            # movimento: verso la preda più vicina, altrimenti a zonzo
            if best is not None:
                want = math.atan2(best.y - p.y, best.x - p.x)
                diff = (want - p.heading + math.pi) % (2 * math.pi) - math.pi
                p.heading += max(-0.15, min(0.15, diff))
            else:
                # CHEMIOTASSI a distanza: sente l'odore dei batteri e va verso
                # una zona abitata (la cambia ogni tanto)
                if p.goal is None or p.age % C.PROTO_GOAL_EVERY == 0:
                    if w.bacteria:
                        b = random.choice(w.bacteria)
                        p.goal = (b.x, b.y)
                if p.goal is not None:
                    want = math.atan2(p.goal[1] - p.y, p.goal[0] - p.x)
                    diff = (want - p.heading + math.pi) % (2 * math.pi) - math.pi
                    p.heading += max(-0.08, min(0.08, diff)) + random.gauss(0, 0.1)
                else:
                    p.heading += random.gauss(0, 0.2)
            sp = C.PROTO_SPEED * p.speed_k * w.move_scale * (0.5 if p.infected else 1.0) * (
                C.PROTO_SATED_SLOW if p.digest else 1.0)           # sazio rallenta
            p.vx = p.vx * 0.8 + math.cos(p.heading) * sp * 0.2
            p.vy = p.vy * 0.8 + math.sin(p.heading) * sp * 0.2
            p.x = min(max(p.x + p.vx, r), C.WORLD_W - r)
            p.y = min(max(p.y + p.vy, r), C.WORLD_H - r)
            if w.has_walls and w.wall_at(p.x, p.y):
                p.x -= p.vx
                p.y -= p.vy
                p.heading += math.pi
            if w.has_rivers and w.river_at(p.x, p.y):
                fx, fy = w.flow_at(p.x, p.y)       # la corrente trascina anche loro
                p.x = min(max(p.x + fx * C.RIVER_FLOW, r), C.WORLD_W - r)
                p.y = min(max(p.y + fy * C.RIVER_FLOW, r), C.WORLD_H - r)
            p.energy -= C.PROTO_METABOLISM * p.speed_k * p.speed_k     # correre costa
            if p.infected:
                p.infected += 1
                if p.infected >= C.HUNTER_INFECT_TICKS:
                    self._burst(p)
                    continue
            if p.energy <= 0 or p.age > C.PROTO_LIFE:
                self._die(p)
                continue
            if p.energy >= C.PROTO_DIVIDE and len(self.list) + len(born) < C.PROTO_MAX:
                p.energy /= 2
                q = Protozoan(p.x + 10, p.y + 10, p.energy, p.heading + math.pi)
                # NATURA: le figlie mutano velocità e gusti
                q.speed_k = min(1.6, max(0.6, p.speed_k + random.gauss(0, C.PROTO_MUT)))
                q.small_k = min(2.0, max(0.0, p.small_k + random.gauss(0, C.PROTO_MUT * 2)))
                born.append(q)
        self.list = [p for p in self.list if p.alive] + born

    def _bite(self, p, b, hunter):
        """Il protozoo prova a inghiottire il batterio."""
        w = self.world
        if b.biofilm and random.random() < C.PROTO_BIOFILM_SHIELD:
            return                              # il biofilm resiste
        if b.spore and random.random() < 0.5:
            return                              # la spora è dura
        if random.random() < C.CAPSULE_GRAZE * b.genome["capsule"]:
            return                              # la capsula fa scivolare via il morso
        if b.filament and random.random() < C.FILAMENT_GRAZE:
            return                              # troppo lungo da inghiottire
        if b.neighbors >= C.MICROCOLONY and random.random() < C.MICROCOLONY_GRAZE:
            return                              # microcolonia compatta
        p.digest = C.PROTO_DIGEST
        if hunter and not p.infected and random.random() < C.HUNTER_SURVIVE * b.genome["hunter"]:
            # inghiottito ma vivo: infetta il protozoo e lo ucciderà da dentro
            p.infected = 1
            p.guest = b
            b.alive = False
            b.cause = "ospite"
            b.log(w.tick, f"viene inghiottito dal protozoo P{p.id} ma sopravvive e lo infetta")
            return
        p.energy += (max(b.energy, 0) + C.PREY_BIOMASS * b.radius ** 2) * C.PROTO_GAIN
        p.eaten += 1
        ni, nj = w.env.cell(p.x, p.y)                       # i protozoi concimano (azoto)
        w.natura.nitrogen[ni, nj] = min(1.0, w.natura.nitrogen[ni, nj] + C.PROTO_N)
        self.bacteria_eaten += 1
        w.add_food(p.x, p.y, C.EGESTION, radius=1)    # ANELLO MICROBICO
        b.die("protozoo")

    def _burst(self, p):
        """Il protozoo infettato muore: dal suo corpo escono nuovi cacciatori."""
        w = self.world
        from bacterium import Bacterium
        g = p.guest
        if g is not None and len(w.bacteria) < C.MAX_BACTERIA:
            for k in range(C.HUNTER_BURST):
                a = random.uniform(0, 2 * math.pi)
                d = Bacterium(p.x + math.cos(a) * p.radius * 0.5, p.y + math.sin(a) * p.radius * 0.5,
                              genome=g.genome.mutated(), energy=C.START_ENERGY,
                              generation=g.generation + 1)
                d.colony, d.species = g.colony, g.species
                d.taste, d.pref = g.taste, g.pref
                d.log(w.tick, f"esce dal protozoo P{p.id} ucciso da dentro")
                w.bacteria.append(d)
                w.births += 1
        self.killed_by_hunters += 1
        self._die(p, by_hunters=True)

    def _die(self, p, by_hunters=False):
        p.alive = False
        self.world.add_food(p.x, p.y, C.PROTO_NUTRIENT, radius=4)
        if not by_hunters and p.hit and p.energy <= 0:
            self.killed_by_hunters += 1          # avvelenato dai cacciatori a contatto
