"""Ambiente realistico: campi chimici a grana grossa e albero delle specie.

Il campo di gioco è diviso in celle di ENV_CELL pixel. In ogni cella il mondo
tiene alcuni "campi" (numpy) che cambiano nel tempo:

  chemo   nutrienti diffusi (CHEMIOTASSI: i batteri risalgono il gradiente)
  signal  molecole segnale dei vegetariani (QUORUM SENSING -> BIOFILM)
  toxin   tossine/antibiotici rilasciati dai produttori (TOSSINE)
  waste   rifiuti metabolici prodotti mangiando (RIFIUTI)
  phage   batteriofagi liberi (FAGI)

più due campi fissi, TEMPERATURA e pH, che creano nicchie diverse.
Qui sta anche l'ALBERO GENEALOGICO delle specie.
"""
import math
import random

import numpy as np

import config as C

# geni usati per misurare la distanza genetica tra specie (il colore no)
SPECIES_GENES = [g for g in C.GENES if g != "hue"]
# geni che possono passare da un batterio all'altro per contatto (plasmidi)
HGT_GENES = [g for g in C.GENES if g not in ("hue", "diet")]


def _blur(g, steps=1):
    """Diffusione: ogni cella si mescola con le 4 vicine (bordi chiusi)."""
    for _ in range(steps):
        p = np.pad(g, 1, mode="edge")
        g = (2 * g + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 6.0
    return g


class Environment:
    def __init__(self, world):
        self.world = world
        self.ew = C.WORLD_W // C.ENV_CELL
        self.eh = C.WORLD_H // C.ENV_CELL
        self.reset()

    def __setstate__(self, state):
        """Salvataggi vecchi: aggiunge i campi nati dopo."""
        self.__dict__.update(state)
        for k, v in (("transduce", {}), ("transductions", 0), ("crispr_new", 0)):
            if not hasattr(self, k):
                setattr(self, k, v)

    def reset(self):
        shape = (self.ew, self.eh)
        self.chemo = np.zeros(shape)
        self.signal = np.zeros(shape)
        self.toxin = np.zeros(shape)
        self.waste = np.zeros(shape)
        self.waste_new = np.zeros(shape)
        self.phage = np.zeros(shape)
        self.temp_base = self._landscape()
        self.temp = self.temp_base.copy()
        self.ph_base = self._landscape()
        self.ph = self.ph_base.copy()
        self.hgt = 0                     # geni passati per contatto
        self.infections = 0
        self.transduce = {}              # TRASDUZIONE: gene portato dai fagi di ogni cella
        self.transductions = 0
        self.crispr_new = 0
        self.next_outbreak = C.PHAGE_OUTBREAK_EVERY

    def _landscape(self):
        """Un campo liscio da 0 a 1 fatto di "colline" e "valli" gaussiane."""
        ii, jj = np.meshgrid(np.arange(self.ew), np.arange(self.eh), indexing="ij")
        g = np.zeros((self.ew, self.eh))
        for _ in range(C.ENV_BLOBS):
            cx, cy = random.uniform(0, self.ew), random.uniform(0, self.eh)
            s = random.uniform(8, 25)
            g += random.choice((-1, 1)) * np.exp(-((ii - cx) ** 2 + (jj - cy) ** 2) / (2 * s * s))
        g -= g.min()
        if g.max() > 0:
            g /= g.max()
        return g

    # --- lettura dei campi -----------------------------------------------------
    def cell(self, x, y):
        i = min(max(int(x // C.ENV_CELL), 0), self.ew - 1)
        j = min(max(int(y // C.ENV_CELL), 0), self.eh - 1)
        return i, j

    def chemo_at(self, x, y):
        return float(self.chemo[self.cell(x, y)])

    def add_waste(self, x, y, eaten):
        self.waste_new[self.cell(x, y)] += eaten * C.WASTE_PER_FOOD

    # --- aggiornamento ---------------------------------------------------------
    def update(self):
        w = self.world
        k = C.ENV_UPDATE_EVERY
        n = C.ENV_CELL // C.FOOD_CELL
        # 1) CHEMIOTASSI: il nutriente medio di ogni cella si diffonde intorno
        food = w.food[:self.ew * n, :self.eh * n].reshape(self.ew, n, self.eh, n).mean(axis=(1, 3))
        self.chemo = _blur(food, C.CHEMO_DIFFUSION)

        bac = w.bacteria
        if bac:
            bx = np.fromiter((b.x for b in bac), float, len(bac))
            by = np.fromiter((b.y for b in bac), float, len(bac))
            ci = np.clip((bx // C.ENV_CELL).astype(int), 0, self.ew - 1)
            cj = np.clip((by // C.ENV_CELL).astype(int), 0, self.eh - 1)
            veg = np.fromiter((not b.predator and not b.spore for b in bac), bool, len(bac))
            r2 = np.fromiter((b.radius * b.radius for b in bac), float, len(bac))
            tox = np.fromiter((0.0 if b.spore or b.dormant else b.genome["toxin"] for b in bac),
                              float, len(bac))
        else:
            ci = cj = np.zeros(0, int)
            veg = np.zeros(0, bool)
            r2 = tox = np.zeros(0)

        # 2) QUORUM SENSING: ogni vegetariano rilascia segnale, che si diffonde
        sig = np.zeros((self.ew, self.eh))
        np.add.at(sig, (ci[veg], cj[veg]), 1.0)
        self.signal = _blur(sig, 1)

        # 6) TOSSINE: rilasciate dai produttori, si degradano e si diffondono
        emit = np.zeros((self.ew, self.eh))
        np.add.at(emit, (ci, cj), tox * r2 * C.TOXIN_EMIT / 100.0 * k)
        self.toxin = _blur(self.toxin * C.TOXIN_DECAY + emit, 1)

        # 8) RIFIUTI: si accumulano dove si mangia, si smaltiscono lentamente
        self.waste = _blur(self.waste * C.WASTE_DECAY + self.waste_new, 1)
        self.waste_new[:] = 0
        # i rifiuti acidificano: il pH effettivo scende
        self.ph = np.clip(self.ph_base - C.WASTE_ACID * self.waste, 0.0, 1.0)

        # 9) FAGI: si degradano; ogni tanto un'epidemia nella zona più affollata
        self.phage = _blur(self.phage * C.PHAGE_DECAY, 1)
        if w.tick >= self.next_outbreak and len(bac) > 50:
            self.next_outbreak = w.tick + C.PHAGE_OUTBREAK_EVERY
            dens = np.zeros((self.ew, self.eh))
            np.add.at(dens, (ci, cj), 1.0)
            i, j = np.unravel_index(int(dens.argmax()), dens.shape)
            self.phage[i, j] += C.PHAGE_SEED

        # BIOLOGIA REALE: ossigeno, acetato, ferro, luce, stagioni
        bio = w.bio
        bio.update(bac, ci, cj, k)
        w.natura.update(bac, ci, cj, k)
        # COLONIE: batteriocine di ogni colonia (danno per tick a ogni batterio)
        bact = w.colonies.chemistry(bac, ci, cj, k)

        # effetti sui singoli batteri
        temp, ph, toxin, waste, phage = self.temp, self.ph, self.toxin, self.waste, self.phage
        chemo, signal = self.chemo, self.signal
        for idx, b in enumerate(bac):
            i, j = ci[idx], cj[idx]
            g = b.genome
            if b.spore:
                # 4) SPORA: germina quando torna il cibo, muore se resta troppo a lungo
                b.spore_age += k * (C.FRUIT_AGE if b.fruit else 1.0)
                if chemo[i, j] > C.SPORE_WAKE_FOOD * b.germ_k:       # (germinazione scaglionata)
                    b.wake_up()
                    b.log(w.tick, "la spora germina: è tornato il cibo")
                elif b.spore_age > C.SPORE_LIFE:
                    b.die("spora")
                continue
            # 7) TEMPERATURA e pH: lo scarto dal preferito costa energia
            dt = temp[i, j] - g["temp_opt"] - b.temp_shift     # (ACCLIMATAZIONE)
            dp = ph[i, j] - g["ph_opt"]
            b.env_stress = C.ENV_STRESS_COST * (dt * dt + dp * dp)
            # 2-3) QUORUM e BIOFILM (solo vegetariani)
            b.quorum = (not b.predator) and signal[i, j] > C.QUORUM_THRESHOLD
            qm = w.natura.quench_max
            if b.quorum and qm is not None and qm.shape == signal.shape and qm[i, j] > C.QUENCH_MIN \
                    and w.natura.quench_col[i, j] != b.colony:
                b.quorum = False            # SPEGNITORI: il segnale è stato distrutto
            slow = b.vx * b.vx + b.vy * b.vy < 0.25
            # il biofilm si forma solo dove c'è nutrimento; quando il cibo
            # finisce si dissolve e i batteri si disperdono (come in natura)
            if b.quorum and slow and chemo[i, j] > C.BIOFILM_FOOD and not b.is_sentinel:
                b.settle = min(b.settle + k, 2 * C.BIOFILM_TICKS)
            else:
                b.settle = max(b.settle - 2 * k, 0)
            was = b.biofilm
            b.biofilm = b.settle >= C.BIOFILM_TICKS
            if b.biofilm != was:
                b.log(w.tick, "entra nel biofilm" if b.biofilm else "lascia il biofilm")
            # (più vicini nel biofilm = matrice più fitta = più protezione)
            shield = (C.BIOFILM_SHIELD * (1.0 - min(C.BIOFILM_CROWD_MAX, C.BIOFILM_CROWD_SHIELD * b.neighbors))
                      if b.biofilm else 1.0)
            if not b.dormant:
                w.social(b)            # imitazione e falsi allarmi
            if b.dormant:
                # in letargo il batterio è una "cellula persistente": tossine,
                # rifiuti e fagi non lo colpiscono finché non si risveglia
                continue
            dmg_bio = bio.cell(b, i, j, k)       # ossigeno, UV, fotosintesi, Q10...
            if b.alive:
                dmg_bio += w.natura.cell(b, i, j, k)   # azoto, sale, umidità, profagi...
            if not b.alive:
                continue
            # 6) TOSSINE: chi le produce è immune alle sue; gli altri resistono col gene
            hurt = max(0.0, 1.0 - g["resistance"] - g["toxin"])
            if b.persister:
                hurt = 0.0                      # le persistenti non sentono tossine
            elif b.heat_shock:
                hurt *= C.HEAT_SHOCK_PROTECT    # le proteine dello shock termico proteggono
            dmg_tox = toxin[i, j] * C.TOXIN_DAMAGE * hurt * shield * k
            # 8) RIFIUTI
            dmg_waste = waste[i, j] * C.WASTE_DAMAGE * k
            # BATTERIOCINE delle colonie rivali (i carnivori non ne sono colpiti)
            dmg_bact = 0.0 if (b.predator or b.persister) else (
                bact[idx] * (1.0 - 0.5 * g["resistance"]) * (1.0 - C.GRAM_BACT * g["gram"]) * shield * k)
            dmg = dmg_tox + dmg_waste + dmg_bact + dmg_bio
            if b.rpos:
                dmg *= C.RPOS_PROTECT           # FASE STAZIONARIA: più robusto
            # FILAMENTAZIONE (risposta SOS): con un forte danno smette di dividersi
            if dmg_tox + dmg_bact + dmg_bio > C.FILAMENT_DAMAGE * k and not b.filament:
                b.filament = C.FILAMENT_TICKS
                b.stressed = C.FILAMENT_TICKS
                b.log(w.tick, "danneggiato: si allunga in un filamento (risposta SOS)")
            if dmg > 0:
                b.energy -= dmg
                if b.energy <= 0:
                    if dmg_bact >= max(dmg_tox, dmg_waste):
                        b.die("batteriocine")
                        w.colonies.bacteriocin_kills += 1
                    else:
                        b.die("tossine" if dmg_tox >= dmg_waste else "rifiuti")
                    continue
            # 9) FAGI: infezione, poi esplosione dopo PHAGE_LATENCY tick
            if b.infected:
                b.infected -= k
                if b.infected <= 0:
                    b.die("fago")
                    self.phage[i, j] += C.PHAGE_BURST
                    w.add_food(b.x, b.y, C.LYSIS_FOOD, radius=1)     # LA LISI NUTRE
                    # TRASDUZIONE: i fagi nuovi portano con sé un gene dell'ospite
                    name = random.choice(HGT_GENES)
                    self.transduce[(i, j)] = (name, g[name])
                    continue
            elif phage[i, j] > 0.5 and not b.prophage:      # (IMMUNITÀ DA SUPERINFEZIONE)
                p = (C.PHAGE_INFECT * phage[i, j] * (1.0 - g["phage_res"]) * shield
                     * (1.0 - C.CAPSULE_PHAGE * g["capsule"])
                     * (1.0 + C.KILL_WINNER * w.natura.sp_frac.get(b.species, 0.0))     # UCCIDI IL VINCITORE
                     * (1.0 - C.OMV_DECOY * (1.0 - g["gram"]) * min(1.0, b.neighbors / 5)))  # VESCICOLE ESCA
                if b.crispr:
                    p *= C.CRISPR_PROTECT          # MEMORIA CRISPR
                if random.random() < p:
                    self.phage[i, j] = max(0.0, self.phage[i, j] - 1)
                    if random.random() < 0.5 * g["phage_res"]:
                        # CRISPR: taglia il DNA del fago e se ne ricorda per sempre
                        if not b.crispr:
                            b.crispr = True
                            self.crispr_new += 1
                            b.log(w.tick, "sconfigge un fago e se lo ricorda (CRISPR)")
                        continue
                    if random.random() < C.LYSOGENY:
                        # LISOGENIA: il fago si nasconde nel DNA come profago
                        b.prophage = True
                        b.log(w.tick, "un fago entra nel suo DNA: ora porta un profago")
                        w.natura.count("lisogeni nuovi")
                        continue
                    if random.random() < C.ABI_CHANCE * g["phage_res"]:
                        # SUICIDIO ALTRUISTA: muore prima che il fago si moltiplichi
                        b.log(w.tick, "infettato, si uccide per non far moltiplicare il fago")
                        b.die("suicidio altruista")
                        w.natura.count("suicidi altruisti")
                        continue
                    b.infected = C.PHAGE_LATENCY
                    b.log(w.tick, "viene infettato da un fago")
                    self.infections += 1
                    t = self.transduce.get((i, j))
                    if t is not None and random.random() < C.TRANSDUCTION:
                        g.genes[t[0]] = t[1]
                        self.transductions += 1


class SpeciesTree:
    """ALBERO GENEALOGICO: ogni specie ricorda il genoma del suo fondatore e la
    specie madre. Quando una figlia si allontana abbastanza dal fondatore della
    sua specie (o cambia dieta), fonda una specie nuova."""

    def __init__(self):
        self.species = {}
        self.next_id = 1

    @staticmethod
    def _vec(genome):
        v = []
        for name in SPECIES_GENES:
            lo, hi, _ = C.GENES[name]
            v.append((genome[name] - lo) / (hi - lo))
        return v

    def new_species(self, b, parent, tick):
        sid = self.next_id
        self.next_id += 1
        kind = ("cannibale" if b.cannibal else "carnivoro") if b.predator else "vegetariano"
        self.species[sid] = {"id": sid, "parent": parent, "founder": self._vec(b.genome),
                             "born": tick, "kind": kind, "hue": b.genome["hue"],
                             "alive": 0, "total": 0, "peak": 0, "extinct": None}
        b.species = sid
        return sid

    def distance(self, b, sid):
        f = self.species[sid]["founder"]
        v = self._vec(b.genome)
        return math.sqrt(sum((a - c) ** 2 for a, c in zip(v, f)) / len(v))

    def check(self, b, tick):
        """Da chiamare per ogni figlia appena nata. True se fonda una specie."""
        old = b.species
        sp = self.species.get(b.species)
        kind = ("cannibale" if b.cannibal else "carnivoro") if b.predator else "vegetariano"
        if sp is not None and sp["kind"] != kind:
            # cambio di dieta: si unisce a una specie dello stesso tipo già nata
            # dalla stessa specie madre, se le somiglia; altrimenti ne fonda una
            for other in self.species.values():
                if (other["kind"] == kind and other["parent"] == b.species and other["alive"] > 0
                        and self.distance(b, other["id"]) <= C.SPECIES_DISTANCE):
                    b.species = other["id"]
                    break
            else:
                self.new_species(b, b.species, tick)
        elif sp is None or self.distance(b, b.species) > C.SPECIES_DISTANCE:
            self.new_species(b, b.species if sp else None, tick)
        self.species[b.species]["total"] += 1
        return b.species != old and self.species[b.species]["total"] == 1

    def count(self, bacteria, tick):
        for sp in self.species.values():
            sp["alive"] = 0
        for b in bacteria:
            sp = self.species.get(b.species)
            if sp:
                sp["alive"] += 1
        for sp in self.species.values():
            sp["peak"] = max(sp["peak"], sp["alive"])
            if sp["alive"] == 0 and sp["extinct"] is None and sp["total"] > 0:
                sp["extinct"] = tick
            elif sp["alive"] > 0:
                sp["extinct"] = None

    def alive_species(self):
        return [sp for sp in self.species.values() if sp["alive"] > 0]

    def lineage(self):
        """Le specie vive e tutti i loro antenati, per disegnare l'albero."""
        keep = set()
        for sp in self.alive_species():
            sid = sp["id"]
            while sid is not None and sid not in keep:
                keep.add(sid)
                sid = self.species[sid]["parent"]
        return [self.species[s] for s in sorted(keep)]
