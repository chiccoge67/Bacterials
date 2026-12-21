"""COLONIE: più ceppi che vivono nello stesso campo.

Ogni colonia ha un nome, un colore (il gene "hue" dei fondatori), una
specialità e rapporti con le altre colonie:

  rivale    (normale) si combattono con le batteriocine e litigano per il cibo
  alleata   niente batteriocine tra loro, allarmi condivisi, incroci più facili
  in guerra il rancore ha superato WAR_HOSTILITY: batteriocine potenziate

Le BATTERIOCINE sono veleni di colonia: chi le produce e i compagni di colonia
(e gli alleati) sono immuni, le altre colonie no. Ogni colonia ha il suo campo
chimico a grana grossa (celle di ENV_CELL pixel), come nei batteri veri.

ALLEANZE: quando una colonia diventa troppo forte, le colonie vicine si
alleano contro di lei e concentrano le batteriocine sul nemico comune.

INCROCI: due batteri di colonie diverse che si toccano possono scambiarsi il
genoma (coniugazione con il pilo). Alla divisione successiva una figlia nasce
ibrida (metà geni dell'uno, metà dell'altro) e a volte fonda una colonia
nuova, che è anche una specie nuova.
"""
import math
import random

import numpy as np

import config as C
from environment import _blur

RIVAL, ALLY, WAR = 0, 1, 2
RELATION_NAMES = {RIVAL: "rivali", ALLY: "alleate", WAR: "in guerra"}


class Colony:
    def __init__(self, cid, name, hue, specialty, tick, parents=None):
        self.id = cid
        self.name = name
        self.hue = hue
        self.specialty = specialty        # specialità di nascita
        self.label = specialty            # specialità attuale (dai geni medi)
        self.born = tick
        self.parents = parents            # (colonia, colonia) se è ibrida
        self.alive = 0
        self.veg = 0
        self.carn = 0
        self.peak = 0
        self.total = 0
        self.extinct = None
        self.cx = self.cy = 0.0           # centro della colonia
        self.energy = 0.0
        self.kills = 0                    # rivali uccisi con le batteriocine
        self.history = []                 # popolazione nel tempo (per la dashboard)


class Colonies:
    def __init__(self, world):
        self.world = world
        self.list = []                    # tutte le colonie mai nate (indice = id)
        self.ew = C.WORLD_W // C.ENV_CELL
        self.eh = C.WORLD_H // C.ENV_CELL
        self.field = np.zeros((C.COLONIES_MAX * 3, self.ew, self.eh), dtype=np.float32)
        self.rel = {}                     # (a, b) con a < b -> RIVAL / ALLY / WAR
        self.hostility = {}               # (a, b) -> rancore accumulato
        self.grace = {}                   # (a, b) -> tick fino a cui sono alleate per nascita
        self.threat = None                # colonia contro cui c'è un'alleanza
        self.hybrids = 0
        self.conjugations = 0
        self.alliances_made = 0
        self.wars = 0
        self.bacteriocin_kills = 0
        self.log = []                     # (tick, testo) dei fatti importanti tra colonie

    # --- nascita delle colonie -------------------------------------------------
    def found(self, hue, specialty, parents=None):
        cid = len(self.list)
        name = C.COLONY_NAMES[cid % len(C.COLONY_NAMES)]
        if cid >= len(C.COLONY_NAMES):
            name += f" {cid // len(C.COLONY_NAMES) + 1}"
        if parents:
            a, b = self.list[parents[0]], self.list[parents[1]]
            name = f"{name} ({a.name[:3]}×{b.name[:3]})"
        col = Colony(cid, name, hue, specialty, getattr(self.world, "tick", 0), parents)
        self.list.append(col)
        if cid >= self.field.shape[0]:   # più campi se servono
            extra = np.zeros((self.field.shape[0], self.ew, self.eh), dtype=np.float32)
            self.field = np.concatenate([self.field, extra])
        return col

    def alive_list(self):
        return [c for c in self.list if c.alive > 0]

    def name(self, cid):
        return self.list[cid].name if 0 <= cid < len(self.list) else "?"

    # --- rapporti ----------------------------------------------------------
    def relation(self, a, b):
        if a == b:
            return ALLY
        key = (a, b) if a < b else (b, a)
        if self.grace.get(key, -1) >= self.world.tick:
            return ALLY
        return self.rel.get(key, RIVAL)

    def allied(self, a, b):
        return a == b or self.relation(a, b) == ALLY

    def _set(self, a, b, r):
        key = (a, b) if a < b else (b, a)
        old = self.rel.get(key, RIVAL)
        if old != r:
            self.rel[key] = r
            n1, n2 = self.name(a), self.name(b)
            if r == ALLY:
                self.alliances_made += 1
                self._note(f"{n1} e {n2} si alleano")
            elif r == WAR:
                self.wars += 1
                self._note(f"{n1} e {n2} entrano in guerra")
            elif old == ALLY:
                self._note(f"finisce l'alleanza tra {n1} e {n2}")
            else:
                self._note(f"{n1} e {n2} fanno la pace")

    def _note(self, text):
        self.log.append((self.world.tick, text))
        if len(self.log) > 200:
            self.log.pop(0)

    # --- aggiornamento periodico ---------------------------------------------
    def update(self):
        """Ogni COLONY_EVERY tick: conti, centri, specialità, alleanze, guerre."""
        w = self.world
        for c in self.list:
            c.alive = c.veg = c.carn = 0
            c.energy = 0.0
            c._sx = c._sy = 0.0
            c._genes = {}
        means = {g: 0.0 for g in set(C.SPECIALTIES.values())}
        n = 0
        for b in w.bacteria:
            c = self.list[b.colony] if b.colony < len(self.list) else None
            if c is None:
                continue
            c.alive += 1
            c._sx += b.x
            c._sy += b.y
            c.energy += b.energy
            if b.predator:
                c.carn += 1
                continue
            c.veg += 1
            for g in means:
                v = b.genome[g]
                c._genes[g] = c._genes.get(g, 0.0) + v
                means[g] += v
            n += 1
        for g in means:
            means[g] /= max(1, n)
        for c in self.list:
            c.history.append(c.alive)
            if len(c.history) > 300:
                c.history.pop(0)
            if c.alive:
                c.cx, c.cy = c._sx / c.alive, c._sy / c.alive
                c.peak = max(c.peak, c.alive)
                c.extinct = None
                if c.veg:
                    # SPECIALITÀ ATTUALE: il gene in cui la colonia supera di più la media
                    best, best_v = c.label, 0.0
                    for spec, g in C.SPECIALTIES.items():
                        lo, hi, _ = C.GENES[g]
                        v = (c._genes[g] / c.veg - means[g]) / (hi - lo)
                        if v > best_v:
                            best, best_v = spec, v
                    c.label = best
            elif c.extinct is None and c.total > 0:
                c.extinct = w.tick
                self._note(f"la colonia {c.name} si è estinta")
        # RANCORE: si dimentica piano; in guerra sopra la soglia
        for key in list(self.hostility):
            self.hostility[key] *= C.HOSTILITY_DECAY
            h = self.hostility[key]
            r = self.rel.get(key, RIVAL)
            if r == RIVAL and h > C.WAR_HOSTILITY:
                self._set(key[0], key[1], WAR)
            elif r == WAR and h < C.WAR_HOSTILITY * 0.3:
                self._set(key[0], key[1], RIVAL)
        self._alliances()

    def _alliances(self):
        alive = [c for c in self.list if c.alive >= C.COLONY_MIN_ALIVE]
        if len(alive) < 3:
            self._dissolve()
            return
        alive.sort(key=lambda c: -c.alive)
        top, second = alive[0], alive[1]
        if self.threat is not None:
            t = self.list[self.threat]
            others = [c for c in alive if c.id != t.id]
            if t.alive < C.ALLIANCE_END * max(c.alive for c in others) or t is not top:
                self._dissolve()
        if self.threat is None and top.alive > C.ALLIANCE_THREAT * second.alive:
            # le colonie vicine alla più forte si alleano contro di lei
            near = [c for c in alive[1:]
                    if math.hypot(c.cx - top.cx, c.cy - top.cy) < C.ALLIANCE_RANGE]
            if len(near) >= 2:
                self.threat = top.id
                self._note(f"{top.name} è troppo forte: {len(near)} colonie si alleano contro di lei")
                for i, a in enumerate(near):
                    for b in near[i + 1:]:
                        self._set(a.id, b.id, ALLY)
                    self._set(a.id, top.id, WAR)

    def _dissolve(self):
        if self.threat is None:
            return
        t = self.threat
        self.threat = None
        for key, r in list(self.rel.items()):
            if r == ALLY:
                self._set(key[0], key[1], RIVAL)
            elif r == WAR and t in key:
                self.hostility[key] = C.WAR_HOSTILITY * 0.5
                self._set(key[0], key[1], RIVAL)

    # --- batteriocine (campi chimici) -------------------------------------
    def chemistry(self, bac, ci, cj, k):
        """Rilascio, degradazione e diffusione delle batteriocine di ogni
        colonia; restituisce per ogni batterio il danno per tick."""
        nc = len(self.list)
        if nc < 2 or not bac:
            self.field[:] *= C.BACTERIOCIN_DECAY
            return np.zeros(len(bac))
        col = np.fromiter((b.colony for b in bac), int, len(bac))
        prod = np.fromiter((0.0 if (b.predator or b.dormant or b.spore) else
                            b.genome["bacteriocin"] * b.radius * b.radius
                            * (1.0 + C.RPOS_BACT * b.rpos) for b in bac),       # fase stazionaria
                           float, len(bac))
        # in guerra se ne produce di più
        at_war = np.zeros(nc, bool)
        for (a, b2), r in self.rel.items():
            if r == WAR:
                at_war[a] = at_war[b2] = True
        boost = np.where(at_war[col], C.WAR_BOOST, 1.0)
        emit = np.zeros((nc, self.ew, self.eh), dtype=np.float32)
        np.add.at(emit, (col, ci, cj), prod * boost * C.BACTERIOCIN_EMIT / 100.0 * k)
        f = self.field[:nc] * C.BACTERIOCIN_DECAY + emit
        for c in range(nc):
            if f[c].any():
                f[c] = _blur(f[c], 1)
        self.field[:nc] = f
        # per ogni colonia: la somma delle batteriocine delle colonie non alleate
        harm = np.zeros((nc, self.ew, self.eh), dtype=np.float32)
        live = [c.id for c in self.list if c.alive > 0 or f[c.id].max() > 0.01]
        for a in live:
            for b2 in live:
                if a != b2 and not self.allied(a, b2):
                    harm[a] += f[b2] * (C.WAR_BOOST if self.relation(a, b2) == WAR else 1.0)
        dmg = harm[col, ci, cj] * C.BACTERIOCIN_DAMAGE
        # il rancore cresce verso chi ti avvelena (la colonia più velenosa nella cella)
        hit = np.nonzero(dmg > 0.02)[0]
        if len(hit):
            for idx in hit[:: max(1, len(hit) // 50)]:
                a = col[idx]
                cell = f[:, ci[idx], cj[idx]].copy()
                cell[a] = 0
                src = int(cell.argmax())
                if src != a:
                    key = (a, src) if a < src else (src, a)
                    self.hostility[key] = self.hostility.get(key, 0.0) + float(dmg[idx]) * 10
        return dmg

    # --- incroci -------------------------------------------------------------
    def conjugate(self, a, b):
        """a riceve da b una copia del genoma (plasmide coniugativo)."""
        a.mate = (b.genome, b.colony, b.species)
        self.conjugations += 1
        a.log(self.world.tick, f"si incrocia con #{b.id} della colonia {self.name(b.colony)}")

    def hybrid(self, d, mate):
        """La figlia d nasce ibrida: geni mescolati con quelli del compagno."""
        from genome import Genome
        mg, mcol, msp = mate
        w = self.world
        genes = {}
        for name, v in d.genome.genes.items():
            genes[name] = v if random.random() < 0.5 else mg.genes.get(name, v)
        lo = min(d.genome["hue"], mg["hue"])
        hi = max(d.genome["hue"], mg["hue"])
        genes["hue"] = (lo + hi) / 2 if hi - lo < 0.5 else ((lo + hi) / 2 + 0.5) % 1.0
        brain = d.genome.brain
        brain.blend(mg.brain)
        d.genome = Genome(genes, brain, d.genome.predator, d.genome.cannibal)
        d.hybrid = True
        # INCOMPATIBILITÀ: genitori molto diversi -> ibrido meno efficiente
        diff = sum(abs(d.genome[n] - mg[n]) / (C.GENES[n][1] - C.GENES[n][0]) for n in C.GENES) / len(C.GENES)
        d.hybrid_far = diff > C.HYBRID_FAR_DIFF
        self.hybrids += 1
        old = d.colony
        parents = (old, mcol)
        alive = len(self.alive_list())
        if alive < C.COLONIES_MAX and random.random() < C.HYBRID_COLONY_CHANCE and old != mcol:
            spec = self.list[old].label if random.random() < 0.5 else self.list[mcol].label
            col = self.found(genes["hue"], spec, parents)
            d.colony = col.id
            col.total += 1
            for p in parents:
                key = (p, col.id) if p < col.id else (col.id, p)
                self.grace[key] = w.tick + C.HYBRID_GRACE
            old_sp = d.species
            w.tree.new_species(d, old_sp, w.tick)          # specie nuova, figlia di entrambe
            w.tree.species[d.species]["hybrid"] = (old_sp, msp)
            d.log(w.tick, f"è un IBRIDO: fonda la colonia {col.name} e la specie S{d.species}")
            self._note(f"un ibrido di {self.name(old)} e {self.name(mcol)} fonda la colonia {col.name}")
        else:
            d.log(w.tick, f"è un ibrido di {self.name(old)} e {self.name(mcol)}")

    # --- disegno -----------------------------------------------------------
    def territory(self):
        """Per la mappa: colonia dominante (batteriocine) in ogni cella, -1 = nessuna."""
        nc = len(self.list)
        if nc == 0:
            return None, None
        f = self.field[:nc]
        top = f.argmax(axis=0)
        val = f.max(axis=0)
        return np.where(val > 0.5, top, -1), val
