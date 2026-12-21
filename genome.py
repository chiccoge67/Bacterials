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
    # OCCHI VERI: 8 raggi (davanti, poi in senso orario). Valore = vicinanza
    # (0..1) × codice del tipo: cibo +1, acqua +0.6, compagno +0.3, muro -0.5,
    # nemico -1
    "occhio_davanti", "occhio_dx45", "occhio_destra", "occhio_dx135",
    "occhio_dietro", "occhio_sx135", "occhio_sinistra", "occhio_sx45",
    "voce_sentita",    # LINGUAGGIO: voce media dei vicini della stessa dieta
    "voce_lato",       # LINGUAGGIO: da che parte arriva la voce più forte (+ destra)
    "sorpresa",        # PREVISIONE: quanto il mondo lo sta sorprendendo
    "fame",            # ORMONI: fame (lenta)
    "paura",           # ORMONI: paura (lenta)
    "sazieta",         # ORMONI: sazietà (lenta)
    "cella_a",         # CERVELLO RICORRENTE: cella di memoria a lungo termine 1
    "cella_b",         # CERVELLO RICORRENTE: cella di memoria a lungo termine 2
]
N_BASE_IN = 13         # ingressi delle versioni precedenti (per i vecchi salvataggi)
EYE0 = 13              # indice del primo occhio
CELL0 = 27             # indice della prima cella di memoria
# Nota: per un predatore i sensi "cibo_*" misurano l'odore delle PREDE invece dei
# nutrienti. Così lo stesso istinto "vai verso il cibo" diventa "insegui le prede".
OUTPUTS = ["rotazione", "spinta", "scatto", "voce"]
# PREVISIONE: i sensi che il cervello prova a prevedere al tick dopo
PREDICT = [0, 7, 5]    # cibo_qui, pericolo_qui, affollamento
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

    def __init__(self, w1=None, w2=None, active=None, conn=None, w3=None):
        if w1 is None:
            w1, w2 = self._instinct()
            active = np.zeros(N_HID, dtype=bool)
            active[:C.BRAIN_HIDDEN] = True
            conn = np.ones((N_HID, N_IN), dtype=bool)
            # i sensi nuovi partono collegati solo in parte: l'evoluzione
            # aggiunge le connessioni utili
            conn[:, N_BASE_IN:] = np.random.rand(N_HID, N_IN - N_BASE_IN) < 0.3
            # i neuroni dell'istinto usano solo i loro ingressi
            w1a = np.asarray(w1)
            conn[:PROTECTED] = w1a[:PROTECTED] != 0
        self.w1 = np.asarray(w1, dtype=np.float64)  # N_HID x N_IN
        self.w2 = np.asarray(w2, dtype=np.float64)  # N_OUT x N_HID
        self.active = np.asarray(active, dtype=bool)
        self.conn = np.asarray(conn, dtype=bool)
        # PREVISIONE: pesi che dai neuroni nascosti prevedono i sensi futuri
        self.w3 = np.zeros((len(PREDICT), N_HID)) if w3 is None else np.asarray(w3, dtype=np.float64)
        self._new_parts()
        self.refresh()

    def _new_parts(self):
        """Parti nate dopo: celle di memoria, attenzione, parte genetica
        (per distinguerla da quella imparata = CULTURA)."""
        if not hasattr(self, "wc"):
            # CELLE DI MEMORIA: candidato (wc) e porta dell'oblio (wf)
            self.wc = np.random.normal(0, 0.3, (C.MEM_CELLS, N_IN))
            self.wf = np.random.normal(0, 0.3, (C.MEM_CELLS, N_IN))
            self.wf[:, INPUTS.index("bias")] = 2.0       # all'inizio ricordano a lungo
        if not hasattr(self, "att"):
            self.att = np.zeros(C.EYE_RAYS)               # ATTENZIONE: preferenze per i raggi
        if not hasattr(self, "w2_born"):
            self.w2_born = self.w2.copy()                 # i pesi con cui è nato

    def learned(self):
        """CULTURA: quello che ha imparato in vita (pesi attuali − pesi di nascita)."""
        return self.w2 - self.w2_born

    def learn_from(self, other, rate):
        """CULTURA: un allievo prende parte del sapere di un maestro."""
        self.w2 += rate * (other.learned() - self.learned())
        np.clip(self.w2, -8, 8, out=self.w2)
        self.e2 = self.w2 * self.active[None, :]

    def __setstate__(self, state):
        """Carica anche i cervelli dei salvataggi vecchi (meno sensi e uscite):
        i sensi nuovi partono scollegati."""
        self.__dict__.update(state)
        n_in = self.w1.shape[1]
        if n_in < N_IN:
            self.w1 = np.hstack([self.w1, np.zeros((N_HID, N_IN - n_in))])
            self.conn = np.hstack([self.conn, np.zeros((N_HID, N_IN - n_in), dtype=bool)])
        if self.w2.shape[0] < N_OUT:
            self.w2 = np.vstack([self.w2, np.zeros((N_OUT - self.w2.shape[0], N_HID))])
        if "w3" not in state:
            self.w3 = np.zeros((len(PREDICT), N_HID))
        self._new_parts()
        for name in ("wc", "wf"):
            m = getattr(self, name)
            if m.shape[1] < N_IN:
                setattr(self, name, np.hstack([m, np.zeros((m.shape[0], N_IN - m.shape[1]))]))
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

    def blend(self, other):
        """INCROCIO: il cervello dell'ibrido è a metà tra i due genitori."""
        self.imitate(other, 0.5)
        if hasattr(self, "w2_born") and hasattr(other, "w2_born"):
            self.w2_born = 0.5 * (self.w2_born + other.w2_born)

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
        # OCCHI: ciò che è buono a destra fa girare a destra, ciò che è
        # cattivo (nemico, muro) a destra fa girare a sinistra
        for name in ("occhio_dx45", "occhio_destra", "occhio_dx135"):
            w1[3][i[name]] = 1.5
        for name in ("occhio_sx45", "occhio_sinistra", "occhio_sx135"):
            w1[3][i[name]] = -1.5
        w2[0] = [0.0] * N_HID
        w2[0][0] = 2.0
        w2[0][3] = 1.5
        w2[1] = [0.0] * N_HID
        w2[1][1] = 2.5
        w2[1][4] = random.gauss(0, 0.3)
        w2[2] = [0.0] * N_HID
        w2[2][2] = 3.0
        w2[2][5] = random.gauss(0, 0.3)
        # la VOCE parte casuale: il suo significato lo trova l'evoluzione
        w2[3] = [random.gauss(0, 0.5) for _ in range(N_HID)]
        return w1, w2

    def think(self, x):
        """Un solo cervello (usato per prove); la simulazione usa think_all."""
        out = think_all([self], np.asarray([x]))
        return tuple(out[0])

    def mutated(self):
        def mut(m):
            mask = np.random.rand(*m.shape) < C.BRAIN_MUTATION_RATE
            return m + mask * np.random.normal(0, C.BRAIN_MUTATION_STRENGTH, m.shape)
        # CULTURA: la parte genetica muta; quella imparata passa (in parte) così com'è
        w1, born = mut(self.w1), mut(self.w2_born)
        w2 = born + C.CULTURE_KEEP * self.learned()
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
            w2[:, i] = born[:, i] = np.random.normal(0, 0.5, N_OUT)
        if random.random() < C.DEL_NEURON_RATE:
            free = [i for i in on if i >= PROTECTED]
            if free:
                active[random.choice(free)] = False
        child = Brain(w1, w2, active, conn, self.w3.copy())
        child.w2_born = born
        child.wc, child.wf, child.att = mut(self.wc), mut(self.wf), mut(self.att)
        return child


def attention_and_cells(brains, X):
    """ATTENZIONE e CELLE DI MEMORIA, per tutti insieme. Modifica X (gli occhi
    pesati dall'attenzione) e restituisce (celle nuove, pesi dell'attenzione)."""
    R = C.EYE_RAYS
    eyes = X[:, EYE0:EYE0 + R]
    A = np.stack([b.att for b in brains]) + C.ATTENTION_SALIENCE * np.abs(eyes)
    A = np.exp(A - A.max(axis=1, keepdims=True))
    A = A / A.sum(axis=1, keepdims=True) * R                  # media 1
    A = C.ATTENTION_MIN + (1 - C.ATTENTION_MIN) * A
    X[:, EYE0:EYE0 + R] = eyes * A
    Wc = np.stack([b.wc for b in brains])
    Wf = np.stack([b.wf for b in brains])
    cand = np.tanh(np.einsum("nij,nj->ni", Wc, X))
    keep = 1.0 / (1.0 + np.exp(-np.einsum("nij,nj->ni", Wf, X)))
    prev = X[:, CELL0:CELL0 + C.MEM_CELLS]
    cells = keep * prev + (1.0 - keep) * cand
    return cells, A


def think_all(brains, X, noise=None, with_hidden=False):
    """Fa "pensare" tutti i batteri insieme (molto più veloce con numpy).
    X: matrice (N, ingressi). Restituisce (N, 4): rotazione, spinta, scatto, voce.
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
    voice = np.tanh(o[:, 3])                      # -1..1 (voce)
    out = np.stack([turn, thrust, sprint, voice], axis=1)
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

    def __setstate__(self, state):
        """Salvataggi vecchi: i geni nati dopo partono dal valore medio."""
        self.__dict__.update(state)
        for name, (lo, hi, mean) in C.GENES.items():
            self.genes.setdefault(name, mean)

    def __getitem__(self, name):
        return self.genes[name]

    def mutated(self, starving=False, hard_times=False, rate=1.0):
        """Copia del genoma con mutazioni casuali (usata alla divisione).
        starving=True se la madre si divide in una zona senza cibo."""
        child = {}
        for name, value in self.genes.items():
            lo, hi, _ = C.GENES[name]
            if random.random() < C.MUTATION_RATE * rate:
                value += random.gauss(0, (hi - lo) * C.MUTATION_STRENGTH)
                if name == "hue":
                    value %= 1.0
                value = _clamp(value, lo, hi)
            child[name] = value
        # TRASPOSONI e DUPLICAZIONE GENICA (rari)
        if random.random() < C.TRANSPOSON * rate:
            name = random.choice([n for n in C.GENES if n != "hue"])
            child[name] = C.GENES[name][0]
        if random.random() < C.GENE_DUP * rate:
            name = random.choice([n for n in C.GENES if n != "hue"])
            lo, hi, _ = C.GENES[name]
            child[name] = _clamp(child[name] + C.GENE_DUP_BOOST * (hi - lo), lo, hi)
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
