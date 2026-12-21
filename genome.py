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
]
# Nota: per un predatore i sensi "cibo_*" misurano l'odore delle PREDE invece dei
# nutrienti. Così lo stesso istinto "vai verso il cibo" diventa "insegui le prede".
OUTPUTS = ["rotazione", "spinta", "scatto"]
N_IN, N_HID, N_OUT = len(INPUTS), C.BRAIN_HIDDEN, len(OUTPUTS)


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Brain:
    """Rete neurale minuscola (ingressi -> nascosto tanh -> uscite)."""

    def __init__(self, w1=None, w2=None):
        if w1 is None:
            w1, w2 = self._instinct()
        self.w1 = np.asarray(w1, dtype=np.float64)  # N_HID x N_IN
        self.w2 = np.asarray(w2, dtype=np.float64)  # N_OUT x N_HID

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
        return Brain(mut(self.w1), mut(self.w2))


def think_all(brains, X):
    """Fa "pensare" tutti i batteri insieme (molto più veloce con numpy).
    X: matrice (N, ingressi). Restituisce (N, 3): rotazione, spinta, scatto."""
    W1 = np.stack([b.w1 for b in brains])
    W2 = np.stack([b.w2 for b in brains])
    h = np.tanh(np.einsum("nij,nj->ni", W1, X))
    o = np.einsum("nij,nj->ni", W2, h)
    turn = np.tanh(o[:, 0])                       # -1..1
    thrust = np.maximum(0.0, np.tanh(o[:, 1]))    # 0..1  (0 = fermo)
    sprint = 1.0 / (1.0 + np.exp(-o[:, 2]))       # 0..1  (scatto)
    return np.stack([turn, thrust, sprint], axis=1)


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
