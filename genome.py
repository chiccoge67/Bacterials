"""Genoma: i geni numerici (tratti fisici) + i pesi del cervello (AI)."""
import math
import random

import numpy as np

import config as C

# Ingressi del cervello (sensi del batterio)
INPUTS = [
    "cibo_qui",        # nutriente nella cella dove si trova
    "cibo_davanti",    # differenza di nutriente davanti rispetto a qui
    "cibo_sinistra",   # differenza a sinistra (45°)
    "cibo_destra",     # differenza a destra (45°)
    "energia",         # riserva di energia (normalizzata)
    "affollamento",    # quanti vicini ha intorno
    "dimensione",      # quanto è vicino alla taglia di divisione
    "pericolo_qui",    # odore di predatori intorno
    "pericolo_lato",   # predatori più a destra (+) o a sinistra (-)
    "bias",            # costante 1
    "cibo_trend",      # MEMORIA: il cibo qui è aumentato (+) o diminuito (-) dal tick prima
    "memoria_a",       # MEMORIA: il neurone nascosto 5 al tick prima
    "memoria_b",       # MEMORIA: il neurone nascosto 6 al tick prima
]
# Nota: per un predatore i sensi "cibo_*" misurano l'odore delle PREDE invece dei
# nutrienti. Così lo stesso istinto "vai verso il cibo" diventa "insegui le prede".
OUTPUTS = ["rotazione", "spinta", "scatto"]
N_IN, N_HID, N_OUT = len(INPUTS), C.BRAIN_MAX_HIDDEN, len(OUTPUTS)
MEM_NEURONS = (4, 5)     # neuroni nascosti che il cervello "ricorda" al tick dopo
PROTECTED = 4            # i neuroni 0-3 (istinto) non vengono mai tolti


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Brain:
    """Rete neurale minuscola (ingressi -> nascosto tanh -> uscite) con FORMA
    variabile: alcuni neuroni nascosti possono essere spenti e ogni connessione
    ingresso->nascosto può esistere o no (maschera). Le mutazioni cambiano
    pesi, connessioni e numero di neuroni (stile NEAT)."""

    def __init__(self, w1=None, w2=None, active=None, conn=None):
        if w1 is None:
            w1, w2 = self._instinct()
            active = np.zeros(N_HID, dtype=bool)
            active[:C.BRAIN_HIDDEN] = True
            conn = np.ones((N_HID, N_IN), dtype=bool)
            # i neuroni dell'istinto usano solo i loro ingressi
            w1a = np.asarray(w1)
            conn[:PROTECTED] = w1a[:PROTECTED] != 0
        self.w1 = np.asarray(w1, dtype=np.float64)  # N_HID x N_IN
        self.w2 = np.asarray(w2, dtype=np.float64)  # N_OUT x N_HID
        self.active = np.asarray(active, dtype=bool)
        self.conn = np.asarray(conn, dtype=bool)
        self.refresh()

    def refresh(self):
        """Pesi effettivi: solo connessioni esistenti e neuroni accesi."""
        self.e1 = self.w1 * self.conn * self.active[:, None]
        self.e2 = self.w2 * self.active[None, :]
        self.size = int((self.conn & self.active[:, None]).sum()) + N_OUT * int(self.active.sum())

    def learn(self, trace, reward):
        """APPRENDIMENTO: rafforza le variazioni provate che hanno reso."""
        self.w2 += C.LEARN_RATE * reward * trace
        np.clip(self.w2, -8, 8, out=self.w2)
        self.e2 = self.w2 * self.active[None, :]

    def imitate(self, other, rate):
        """IMITAZIONE: si avvicina ai pesi di un altro cervello."""
        self.w1 += rate * (other.w1 - self.w1)
        self.w2 += rate * (other.w2 - self.w2)
        self.refresh()

    @staticmethod
    def _instinct():
        """Pesi iniziali: un "istinto" semplice più un po' di rumore casuale.
        L'evoluzione parte da qui e può cambiarlo.
          - gira verso il cibo (o verso la preda, se carnivoro)
          - nuota se qui c'è poco cibo e hai energia; se l'energia è poca
            rallenta, se è pochissima fermati (a riposo si recupera)
          - fermati a mangiare dove c'è tanto cibo
          - se senti un carnivoro: scatta e gira dalla parte opposta"""
        w1 = [[random.gauss(0, 0.3) for _ in range(N_IN)] for _ in range(N_HID)]
        w2 = [[random.gauss(0, 0.3) for _ in range(N_HID)] for _ in range(N_OUT)]
        i = {name: k for k, name in enumerate(INPUTS)}
        # neurone 0: cibo a destra - cibo a sinistra -> rotazione
        w1[0] = [0.0] * N_IN
        w1[0][i["cibo_destra"]] = 6.0
        w1[0][i["cibo_sinistra"]] = -6.0
        # neurone 1: poco cibo qui + energia sufficiente -> nuota
        w1[1] = [0.0] * N_IN
        w1[1][i["cibo_qui"]] = -4.0
        w1[1][i["energia"]] = 3.0
        w1[1][i["bias"]] = -0.3
        # neurone 2: pericolo -> scatto
        w1[2] = [0.0] * N_IN
        w1[2][i["pericolo_qui"]] = 4.0
        w1[2][i["bias"]] = -1.0
        # neurone 3: pericolo a destra -> gira a sinistra (fuga)
        w1[3] = [0.0] * N_IN
        w1[3][i["pericolo_lato"]] = -5.0
        w2[0] = [0.0] * N_HID
        w2[0][0] = 2.0
        w2[0][3] = 1.5
        w2[1] = [0.0] * N_HID
        w2[1][1] = 2.5
        w2[1][4] = random.gauss(0, 0.3)
        w2[2] = [0.0] * N_HID
        w2[2][2] = 3.0
        w2[2][5] = random.gauss(0, 0.3)
        return w1, w2

    def think(self, x):
        """Un solo cervello (usato per prove); la simulazione usa think_all."""
        out = think_all([self], np.asarray([x]))
        return tuple(out[0])

    def mutated(self):
        def mut(m):
            mask = np.random.rand(*m.shape) < C.BRAIN_MUTATION_RATE
            return m + mask * np.random.normal(0, C.BRAIN_MUTATION_STRENGTH, m.shape)
        w1, w2 = mut(self.w1), mut(self.w2)
        active, conn = self.active.copy(), self.conn.copy()
        # MUTAZIONI DI FORMA
        on = np.flatnonzero(active)
        off = np.flatnonzero(~active)
        if random.random() < C.ADD_CONN_RATE and len(on):
            i, j = random.choice(on), random.randrange(N_IN)
            if not conn[i, j]:
                conn[i, j] = True
                w1[i, j] = random.gauss(0, 1.0)
        if random.random() < C.DEL_CONN_RATE and len(on):
            i = random.choice(on)
            js = np.flatnonzero(conn[i])
            if len(js) > 1:
                conn[i, random.choice(js)] = False
        if random.random() < C.ADD_NEURON_RATE and len(off):
            i = random.choice(off)
            active[i] = True
            conn[i] = np.random.rand(N_IN) < 0.3
            w1[i] = np.random.normal(0, 1.0, N_IN)
            w2[:, i] = np.random.normal(0, 0.5, N_OUT)
        if random.random() < C.DEL_NEURON_RATE:
            free = [i for i in on if i >= PROTECTED]
            if free:
                active[random.choice(free)] = False
        return Brain(w1, w2, active, conn)


def think_all(brains, X, noise=None, with_hidden=False):
    """Fa "pensare" tutti i batteri insieme (molto più veloce con numpy).
    X: matrice (N, ingressi). Restituisce (N, 3): rotazione, spinta, scatto.
    noise: variazioni di prova sulle uscite (apprendimento)."""
    W1 = np.stack([b.e1 for b in brains])
    W2 = np.stack([b.e2 for b in brains])
    h = np.tanh(np.einsum("nij,nj->ni", W1, X))
    o = np.einsum("nij,nj->ni", W2, h)
    if noise is not None:
        o = o + noise
    turn = np.tanh(o[:, 0])                       # -1..1
    thrust = np.maximum(0.0, np.tanh(o[:, 1]))    # 0..1  (0 = fermo)
    sprint = 1.0 / (1.0 + np.exp(-o[:, 2]))       # 0..1  (scatto)
    out = np.stack([turn, thrust, sprint], axis=1)
    return (out, h) if with_hidden else out


class Genome:
    def __init__(self, genes=None, brain=None, predator=False, cannibal=False):
        self.predator = predator
        self.cannibal = predator and cannibal   # solo un carnivoro può essere cannibale
        if genes is None:
            genes = {}
            for name, (lo, hi, mean) in C.GENES.items():
                spread = (hi - lo) * 0.05
                genes[name] = _clamp(random.gauss(mean, spread), lo, hi)
        self.genes = genes
        self.brain = brain or Brain()

    def __getitem__(self, name):
        return self.genes[name]

    def mutated(self, starving=False, hard_times=False):
        """Copia del genoma con mutazioni casuali (usata alla divisione).
        starving=True se la madre si divide in una zona senza cibo."""
        child = {}
        for name, value in self.genes.items():
            lo, hi, _ = C.GENES[name]
            if random.random() < C.MUTATION_RATE:
                value += random.gauss(0, (hi - lo) * C.MUTATION_STRENGTH)
                if name == "hue":
                    value %= 1.0
                value = _clamp(value, lo, hi)
            child[name] = value
        predator = self.predator
        cannibal = self.cannibal
        if predator:
            if random.random() < C.CARNIVORE_REVERT:
                predator = False
            # CANNIBALI: la mutazione è più probabile quando i carnivori sono
            # in difficoltà (poche prede vegetariane intorno)
            if cannibal:
                if random.random() < C.CANNIBAL_REVERT:
                    cannibal = False
            else:
                p = C.CANNIBAL_MUTATION_STRESS if hard_times else C.CANNIBAL_MUTATION_BASE
                cannibal = random.random() < p
        else:
            p = C.CARNIVORE_MUTATION_STRESS if starving else C.CARNIVORE_MUTATION_BASE
            if random.random() < p:
                predator = True
                # il nuovo carnivoro nasce già con una dieta a caso: da subito
                # più cacciatore o più saprofago
                child["diet"] = random.random()
        return Genome(child, self.brain.mutated(), predator, cannibal)
