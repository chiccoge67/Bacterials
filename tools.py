"""Strumenti: salvataggio e caricamento, esportazione CSV, modalità veloce senza grafica."""
import csv
import math
import datetime
import glob
import gzip
import os
import pickle
import random
import sys
import time

import numpy as np

import config as C

HERE = os.path.dirname(os.path.abspath(__file__))


def _stamp():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


# --- 1) SALVATAGGIO E CARICAMENTO -----------------------------------------------
def save_world(world, name=None):
    """Salva tutta la colonia (batteri, cervelli, ambiente, storia) in un file."""
    folder = os.path.join(HERE, C.SAVE_DIR)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name or f"colonia_{_stamp()}_tick{world.tick}.pkl")
    with gzip.open(path, "wb", compresslevel=3) as f:      # compresso
        pickle.dump({"world": world, "random": random.getstate(),
                     "numpy": np.random.get_state()}, f, protocol=pickle.HIGHEST_PROTOCOL)
    return path


def list_saves():
    """Salvataggi dal più recente al più vecchio."""
    files = glob.glob(os.path.join(HERE, C.SAVE_DIR, "*.pkl"))
    return sorted(files, key=os.path.getmtime, reverse=True)


def load_world(path):
    with gzip.open(path, "rb") as f:
        data = pickle.load(f)
    random.setstate(data["random"])
    np.random.set_state(data["numpy"])
    return data["world"]


# --- 8) ESPORTAZIONE CSV ---------------------------------------------------------
def export_csv(world):
    """Scrive due file CSV (separatore ';', per Excel in italiano):
    storico_*.csv  andamento nel tempo; genomi_*.csv  un batterio per riga."""
    folder = os.path.join(HERE, C.EXPORT_DIR)
    os.makedirs(folder, exist_ok=True)
    stamp = f"{_stamp()}_tick{world.tick}"
    hist_path = os.path.join(folder, f"storico_{stamp}.csv")
    rows = list(world.history_full)
    keys = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with open(hist_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(keys)
        for r in rows:
            w.writerow([_num(r.get(k, "")) for k in keys])
    gen_path = os.path.join(folder, f"genomi_{stamp}.csv")
    genes = list(C.GENES)
    with open(gen_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "specie", "tipo", "generazione", "eta", "energia", "acqua", "raggio", "x", "y",
                    "stato", "neuroni", "connessioni", "prede"] + genes)
        for b in world.bacteria:
            kind = ("cannibale" if b.cannibal else "saprofago" if b.scavenger else "predatore") \
                if b.predator else "vegetariano"
            state = ("spora" if b.spore else "letargo" if b.dormant else "biofilm" if b.biofilm
                     else "infetto" if b.infected else "attivo")
            br = b.genome.brain
            w.writerow([b.id, f"S{b.species}", kind, b.generation, b.age, _num(b.energy), _num(b.water),
                        _num(b.radius), int(b.x), int(b.y), state, int(br.active.sum()), br.size, b.kills]
                       + [_num(b.genome[g]) for g in genes])
    return hist_path, gen_path


def _num(v):
    """Numeri con la virgola decimale, come li vuole Excel in italiano."""
    if isinstance(v, float):
        return f"{v:.4f}".replace(".", ",")
    return v


# --- 7) MODALITÀ VELOCE SENZA GRAFICA ---------------------------------------------
def run_fast(ticks, seed=None, load=None):
    """Fa correre la simulazione senza finestra, il più veloce possibile, e
    stampa i risultati. Alla fine salva la colonia ed esporta i CSV."""
    from world import World
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)
    world = load_world(load) if load else World()
    start = time.time()
    last = start
    target = world.tick + ticks
    print(f"BACTERIALS veloce: {ticks} tick da tick {world.tick}")
    while world.tick < target:
        world.step()
        if world.tick % 500 == 0 or world.tick == target:
            s = world.stats()
            now = time.time()
            speed = 500 / max(now - last, 1e-6)
            last = now
            print(f"tick {world.tick:6d}  vegetariani {s['vegetariani']:4d}  carnivori {s['carnivori']:4d}"
                  f"  specie {s['specie_vive']:3d}  ({speed:.0f} tick/s)")
            sys.stdout.flush()
        if not world.bacteria:
            print("La colonia si è estinta.")
            break
    print(f"Fatto in {time.time() - start:.0f} s.")
    print("Salvato:", save_world(world))
    for p in export_csv(world):
        print("Esportato:", p)
    return world


# --- ALLEVAMENTO E ARENA ------------------------------------------------------------
def _champion_dir():
    return os.path.join(HERE, C.SAVE_DIR, C.CHAMPION_DIR)


def save_champion(b):
    """Salva il genoma (geni + cervello) di un batterio come CAMPIONE."""
    import copy
    folder = _champion_dir()
    os.makedirs(folder, exist_ok=True)
    kind = ("cannibale" if b.cannibal else "saprofago" if b.scavenger else "predatore") \
        if b.predator else "vegetariano"
    name = f"#{b.id} {kind} S{b.species} gen {b.generation}"
    path = os.path.join(folder, f"campione_{_stamp()}_{b.id}.pkl")
    with gzip.open(path, "wb") as f:
        pickle.dump({"nome": name, "genome": copy.deepcopy(b.genome)}, f,
                    protocol=pickle.HIGHEST_PROTOCOL)
    return name


def list_champions():
    files = sorted(glob.glob(os.path.join(_champion_dir(), "*.pkl")), key=os.path.getmtime)
    out = []
    for p in files:
        try:
            with gzip.open(p, "rb") as f:
                out.append(pickle.load(f))
        except Exception:
            pass
    return out


def arena(champions=None, ticks=C.ARENA_TICKS, progress=None):
    """ARENA: ogni campione entra con ARENA_COPIES copie in un mondo nuovo,
    insieme a vegetariani comuni (prede per i campioni carnivori). Vince chi
    dopo `ticks` tick ha più discendenti vivi (poi energia e prede).
    Lo stato del caso della simulazione principale non viene toccato."""
    import copy
    from bacterium import Bacterium
    from world import World
    champions = list_champions() if champions is None else champions
    if not champions:
        return []
    rs, ns = random.getstate(), np.random.get_state()
    try:
        random.seed(12345)
        np.random.seed(12345)
        w = World()
        w.arena = True
        cx, cy = C.WORLD_W / 2, C.WORLD_H / 2
        bs = []
        for team, ch in enumerate(champions):
            for _ in range(C.ARENA_COPIES):
                a, d = random.uniform(0, 2 * math.pi), random.uniform(0, 150)
                b = Bacterium(cx + math.cos(a) * d, cy + math.sin(a) * d,
                              genome=copy.deepcopy(ch["genome"]))
                b.team = team
                bs.append(b)
        for _ in range(C.ARENA_COPIES * 2):          # prede comuni, senza squadra
            a, d = random.uniform(0, 2 * math.pi), random.uniform(0, 150)
            bs.append(Bacterium(cx + math.cos(a) * d, cy + math.sin(a) * d))
        sid = next(iter(w.tree.species))
        for b in bs:
            b.species = sid
        w.bacteria = bs
        kills = [0] * len(champions)
        for t in range(ticks):
            w.step()
            if progress and t % 100 == 0:
                progress(t / ticks)
        res = []
        for team, ch in enumerate(champions):
            mine = [b for b in w.bacteria if b.team == team]
            energy = sum(b.energy for b in mine)
            kills = sum(b.kills for b in mine)
            res.append({"nome": ch["nome"], "vivi": len(mine), "energia": energy, "prede": kills,
                        "punti": len(mine) * 10 + energy / 100 + kills})
        res.sort(key=lambda r: -r["punti"])
        return res
    finally:
        random.setstate(rs)
        np.random.set_state(ns)
