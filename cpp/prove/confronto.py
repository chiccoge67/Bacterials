"""CONFRONTO tra la versione Python e quella C++, numero per numero.

Mette nella versione Python lo stesso generatore di numeri a caso del C++
(src/rng.h, splitmix64), fa correre entrambe con lo stesso seme e controlla che
a ogni tick coincidano: numeri estratti, popolazione, somme di posizioni,
energia, acqua, raggi e cibo, nascite, morti, cadaveri, protozoi.

    python confronto.py SEME TICK [--misto] [NOME=VALORE ...]

Le regole nate solo nel C++ (NEW_RULES) vengono spente: così si controlla che
tutto il resto sia rimasto com'era.

Con --misto si parte da batteri con geni, energia ed età a caso (anche
carnivori e cannibali) e si usano tutti gli strumenti e gli eventi: così in
pochi tick si prova quasi tutto il codice.

I NOME=VALORE cambiano un parametro in tutte e due le versioni (utile per
provare subito quello che di solito succede tardi, come l'arrivo dei protozoi).
Dopo molti tick piccolissime differenze di arrotondamento (le somme di numpy
sono fatte in un altro ordine) crescono e le due partite si separano: è
normale, perché la simulazione è caotica.
"""
import math
import os
import random
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
NEW_RULES = {"FOOD_PUSH": 0, "OMNI_FOUNDERS": 0, "FOOD_SHAPE": "0, 0, 0",
             "TERRAIN": 0, "SHAPES": 0, "SOFT_BODIES": 0, "CURRENTS": 0, "SYMBIOSIS": 0, "BIG_COLONIES": 0, "MULTICELL": 0}
NEW_STATS = {"onnivori", "sfere", "bastoncini", "bastoncini_lunghi", "spirali", "nei_cunicoli", "nella_corrente", "dipendenti", "in_simbiosi", "multicellulari", "organismi", "corpo_max"}   # colonne dello storico che Python non ha
MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
state = draws = 0


def rnd():
    global state, draws
    draws += 1
    state = (state + GAMMA) & MASK
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    z ^= z >> 31
    return (z >> 11) / 9007199254740992.0


def gauss(mean=0.0, sigma=1.0):
    u, v = rnd(), rnd()
    return mean + sigma * math.sqrt(-2.0 * math.log(1.0 - u)) * math.cos(2 * math.pi * v)


def randrange(n):
    return int(rnd() * n)


def shuffle(v):
    for i in range(len(v) - 1, 0, -1):
        j = randrange(i + 1)
        v[i], v[j] = v[j], v[i]


def sample(v, k):
    v = list(v)
    for i in range(k):
        j = i + randrange(len(v) - i)
        v[i], v[j] = v[j], v[i]
    return v[:k]


def choices(v, weights):
    u, s = rnd() * sum(weights), 0
    for x, p in zip(v, weights):
        s += p
        if u < s:
            return [x]
    return [v[-1]]


def array(f, shape):
    n = int(np.prod(shape)) if shape != () else 1
    a = np.array([f() for _ in range(n)], dtype=float)
    return a.reshape(shape)


class Shim:
    """Sostituto di np.random.default_rng: continua la stessa sequenza."""

    def __init__(self, _seed):
        global state, draws      # l'estrazione del seme non conta
        state = (state - GAMMA) & MASK
        draws -= 1

    def random(self, shape=()):
        a = array(rnd, shape)
        return float(a) if shape == () else a

    def integers(self, lo, hi=None):
        return randrange(lo) if hi is None else lo + randrange(hi - lo)

    def uniform(self, a, b):
        return a + (b - a) * rnd()


def patch():
    random.random = rnd
    random.uniform = lambda a, b: a + (b - a) * rnd()
    random.gauss = gauss
    random.randrange = randrange
    random.choice = lambda v: v[randrange(len(v))]
    random.shuffle, random.sample, random.choices = shuffle, sample, choices
    np.random.rand = lambda *s: array(rnd, s)
    np.random.normal = lambda m, s, shape: array(lambda: gauss(m, s), shape)
    np.random.default_rng = Shim
    np.float32 = np.float64      # il C++ usa sempre double


def mix(w, C):
    for b in w.bacteria:
        for g, (lo, hi, _) in C.GENES.items():
            if g != "hue":
                b.genome.genes[g] = lo + (hi - lo) * rnd()
        b.genome.predator = rnd() < 0.2
        b.genome.cannibal = b.genome.predator and rnd() < 0.3
        b.age = int(rnd() * 3000)
        b.radius = 4 + 5 * rnd()
        b.energy = rnd() * b.max_energy
        b.water = rnd()


def tools(w):
    x, y = w.homes[0]
    t = w.tick
    if t == 20: w.paint_walls(x + 300, y, 60)
    if t == 30: w.add_oasis(x + 500, y + 500)
    if t == 35: w.add_pond(x - 300, y)
    if t == 40: w.add_toxin(x, y)
    if t == 45: w.add_food(x, y)
    if t in (50, 90): w.toggle_regions()
    if t == 100: w.erase(x - 300, y, 200)
    if t % 25 == 0: w.start_event(w.EVENTS[t // 25 % 8])
    if t % 10 == 0: w.spawn(x, y + t)
    if t % 12 == 0:
        b = w.bacterium_at(x, y, 500)
        if b is not None:
            (w.reward if t % 24 else w.punish)(b)


def python_world(seed, params, mixed):
    """Il mondo Python con lo stesso caso e gli stessi parametri del C++."""
    global state
    patch()
    import config as C
    for name, value in params:
        old = getattr(C, name)
        setattr(C, name, int(float(value)) if isinstance(old, int) else float(value))
    import genome
    init = genome.Brain.__init__

    def brain_init(self, w1=None, *a, **k):
        if w1 is not None:       # una copia: le celle di memoria le mette chi copia
            self.wc = np.zeros((C.MEM_CELLS, genome.N_IN))
            self.wf = np.zeros((C.MEM_CELLS, genome.N_IN))
        init(self, w1, *a, **k)
    genome.Brain.__init__ = brain_init
    from world import World
    state = seed
    w = World()
    if mixed:
        mix(w, C)
    return w


def run_python(seed, ticks, params, detail, mixed):
    w = python_world(seed, params, mixed)
    dump = []

    def line():
        bs = w.bacteria
        if w.tick == detail:
            for b in bs:
                dump.append((b.id, b.species, b.x, b.y, b.heading, b.energy, b.water, b.radius, b.alarm, b.fear))
        return (w.tick, draws, len(bs), sum(b.x for b in bs), sum(b.y for b in bs), sum(b.energy for b in bs),
                sum(b.water for b in bs), sum(b.radius for b in bs), float(w.food.sum()), w.births,
                sum(w.deaths.values()), len(w.corpses), len(w.protozoa.list), len(w.natura.bdellos))
    yield line(), dump
    for _ in range(ticks):
        w.step()
        if mixed:
            tools(w)
        yield line(), dump
    if w.history_full:
        STATS.update(w.history_full[-1])


STATS = {}
NAMES = ("tick", "estrazioni", "batteri", "somma x", "somma y", "energia", "acqua", "raggi", "cibo", "nascite",
         "morti", "cadaveri", "protozoi", "bdellovibrio")


def main():
    seed, ticks = int(sys.argv[1]), int(sys.argv[2])
    params, detail, mixed = [], -1, "--misto" in sys.argv
    for a in sys.argv[3:]:
        if a.startswith("--dettagli="):
            detail = int(a.split("=")[1])
        elif a != "--misto":
            params.append(a.split("="))
    exe = os.environ.get("TRACCIA", os.path.join(HERE, "..", "build", "prova_traccia"))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.writelines(f"{n} = {v}\n" for n, v in [*NEW_RULES.items(), *params])
    out = subprocess.run([exe, str(seed), str(ticks), f.name, "--dettagli", str(detail)]
                         + ["--misto"] * mixed,
                         capture_output=True, text=True, check=True).stdout.splitlines()
    os.unlink(f.name)
    cpp = [tuple(map(float, r.split())) for r in out if r[0] not in "#@"]
    cpp_dump = [tuple(map(float, r[1:].split())) for r in out if r.startswith("#")]
    cpp_stats = {r[1:].split()[0]: float(r.split()[1]) for r in out if r.startswith("@")
                 and r[1:].split()[0] not in NEW_STATS and not r.startswith("@tratto_")}
    worst = 0.0
    for (row, dump), other in zip(run_python(seed, ticks, params, detail, mixed), cpp):
        bad = [(n, a, b) for n, a, b in zip(NAMES, row, other) if abs(a - b) > 1e-6 * max(1.0, abs(a))]
        worst = max([worst] + [abs(a - b) / max(1.0, abs(a)) for a, b in zip(row, other)])
        if row[0] == detail:
            for a, b in zip(dump, cpp_dump):
                diff = [k for k in range(10) if abs(a[k] - b[k]) > 1e-9 * max(1, abs(a[k]))]
                if diff:
                    print("batterio", a[0], "campi diversi", diff, a, b, sep="\n   ")
        if bad:
            print(f"DIVERSI al tick {row[0]}:")
            for n, a, b in bad:
                print(f"   {n:12s} Python {a:.10g}   C++ {b:.10g}")
            return 1
    bad = [k for k, v in cpp_stats.items() if abs(v - STATS[k]) > 1e-4 * max(1.0, abs(v))]
    if bad or len(cpp_stats) != len(STATS) - 1 - 4 * ("reg_NO" in STATS):
        print("STATISTICHE DIVERSE:", bad)
        return 1
    print(f"UGUALI per {ticks} tick (seme {seed}); differenza relativa massima {worst:.1e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
