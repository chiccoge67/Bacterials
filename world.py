"""Il mondo: terreno di coltura (nutrienti), popolazione, interazioni, statistiche."""
import math
import random
from collections import defaultdict, deque

import numpy as np

import config as C
from bacterium import Bacterium
from environment import Environment, SpeciesTree, HGT_GENES
from colonies import Colonies
from predators import Protozoa
from biology import Biology
from natura import Natura
from genome import think_all
import genome as genome_mod

FOOD_AREA = (C.FOOD_CELL / 10.0) ** 2  # una cella contiene FOOD_AREA "unità 10×10" di nutriente
HASH_CELL = 50  # lato delle celle per la ricerca dei vicini
# OCCHI: indici dei tipi visti e loro codici
EYE_NAMES = list(C.EYE_CODE)
EYE_FOOD, EYE_WATER, EYE_MATE, EYE_WALL, EYE_ENEMY = (EYE_NAMES.index(k) for k in
                                                      ("cibo", "acqua", "compagno", "muro", "nemico"))
EYE_CODES = np.array([C.EYE_CODE[k] for k in EYE_NAMES])
VOICE_R2 = C.VOICE_RADIUS ** 2


class Oasis:
    """Una zona di cibo circolare. Il profilo (1 al centro, 0 al bordo) dice
    quanto nutriente può contenere ogni cella."""

    def __init__(self, world, x, y, r, fill, kind=None):
        self.world = world
        self.x, self.y, self.r = x, y, r
        # TIPO DI CIBO dell'oasi (zuccheri, proteine, grassi)
        self.kind = (kind if kind is not None else
                     random.choices(range(len(C.FOOD_KINDS)), C.FOOD_KIND_SHARE)[0])
        n = C.FOOD_CELL
        self.i0, self.j0 = max(int((x - r) // n), 0), max(int((y - r) // n), 0)
        self.i1 = min(int((x + r) // n) + 1, world.gw)
        self.j1 = min(int((y + r) // n) + 1, world.gh)
        ii = (np.arange(self.i0, self.i1) + 0.5) * n
        jj = (np.arange(self.j0, self.j1) + 0.5) * n
        d = np.sqrt((ii[:, None] - x) ** 2 + (jj[None, :] - y) ** 2) / r
        self.profile = (np.clip(1 - d * d, 0, 1) ** 0.5 * C.FOOD_MAX).astype(np.float32)
        self.capacity = float(self.profile.sum())
        kpatch = world.food_kind[self.i0:self.i1, self.j0:self.j1]
        kpatch[self.profile > 0] = self.kind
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
    genes = None              # DNA del morto (per la trasformazione)
    predator = False

    def __init__(self, b):
        self.x, self.y, self.radius, self.heading = b.x, b.y, b.radius, b.heading
        self.energy0 = C.CORPSE_ENERGY * b.radius ** 2 + max(b.energy, 0)
        self.energy = self.energy0
        self.ticks = C.CORPSE_TICKS
        self.hue = b.genome["hue"]
        self.was_carnivore = b.predator
        self.genes = dict(b.genome.genes)     # il DNA del morto (TRASFORMAZIONE)

    @property
    def alive(self):          # "disponibile come cibo"
        return self.energy > 0.5 and self.ticks > 0


class World:
    VIEW = C.CARN_VIEW  # portata della vista dei carnivori
    def __init__(self):
        self.gw = C.WORLD_W // C.FOOD_CELL
        self.gh = C.WORLD_H // C.FOOD_CELL
        self.sw = C.WORLD_W // C.SCENT_CELL
        self.sh = C.WORLD_H // C.SCENT_CELL
        self.reset()

    def __setstate__(self, state):
        """Salvataggi vecchi: aggiunge i contatori nati dopo."""
        self.__dict__.update(state)
        for k, v in (("_oasis_info", None), ("fights", 0), ("yields", 0), ("unmasked", 0),
                     ("feigns", 0), ("traps", 0), ("arena", False), ("built", {}), ("farms", {}),
                     ("trades", 0), ("teachings", 0), ("walls_built", 0), ("farms_sown", 0),
                     ("iq", None), ("iq_parts", None), ("iq_base", None), ("iq_food", 0.0),
                     ("iq_mark", None)):
            if not hasattr(self, k):
                setattr(self, k, v)
        if not hasattr(self, "food_kind"):
            self.food_kind = np.zeros_like(self.food, dtype=np.int8)
        if not hasattr(self, "river"):
            self.river = np.zeros((self.gw, self.gh), dtype=bool)
            self.flow = np.zeros((2, self.gw, self.gh), dtype=np.float32)
            self.river_lines, self.river_cells, self.has_rivers = [], (np.zeros(0, int),) * 2, False
            self.river_crossings, self.drowned_count = 0, 0
        if not hasattr(self, "bio"):
            self.bio = Biology(self)
            self.regrow_season = 1.0
        if not hasattr(self, "protozoa"):
            self.protozoa = Protozoa(self)
        if not hasattr(self, "natura"):
            self.natura = Natura(self)
        if not hasattr(self, "colonies"):
            # salvataggio di prima delle colonie: tutti in un'unica colonia
            self.colonies = Colonies(self)
            self.colonies.found(0.55, "raccoglitrice").total = len(self.bacteria)
            self.homes = [(C.WORLD_W / 2, C.WORLD_H / 2)]

    def reset(self):
        # Il campo è deserto, tranne le oasi
        self.food = np.zeros((self.gw, self.gh), dtype=np.float32)
        self.food_kind = np.zeros((self.gw, self.gh), dtype=np.int8)   # tipo di cibo di ogni cella
        self.oases = []
        self.oases_dried = 0
        # ZONE di oasi: la prima al centro, dove nasce la colonia
        self.clusters = [(C.WORLD_W / 2, C.WORLD_H / 2)]
        m = C.CLUSTER_RADIUS * 0.8
        for _ in range(2000):
            if len(self.clusters) >= C.OASIS_CLUSTERS:
                break
            x, y = random.uniform(m, C.WORLD_W - m), random.uniform(m, C.WORLD_H - m)
            if all(math.hypot(x - cx, y - cy) > 1.6 * C.CLUSTER_RADIUS for cx, cy in self.clusters):
                self.clusters.append((x, y))
        # la prima oasi è al centro della prima zona
        # (di zuccheri: i fondatori non hanno ancora gli enzimi)
        self._new_oasis(C.WORLD_W / 2, C.WORLD_H / 2, fill=1.0, radius=C.OASIS_RADIUS[1], kind=0)
        # COLONIE: ogni colonia fondatrice ha la sua oasi di zuccheri in una zona diversa
        # COLONY_PER_CLUSTER colonie per zona, intorno al centro della zona (dove
        # c'è un'oasi contesa): così le colonie della stessa zona si incontrano
        self.homes = []
        P = C.COLONY_PER_CLUSTER
        for k in range(C.COLONIES_START):
            cx, cy = self.clusters[(k // P) % len(self.clusters)]
            if k % P == 0:
                a0 = random.uniform(0, 2 * math.pi)
            ang = a0 + math.radians(C.COLONY_HOME_ANGLES[k % P])
            x = min(max(cx + math.cos(ang) * C.COLONY_HOME_DIST, 600), C.WORLD_W - 600)
            y = min(max(cy + math.sin(ang) * C.COLONY_HOME_DIST, 600), C.WORLD_H - 600)
            self._new_oasis(x, y, fill=1.0, radius=C.OASIS_RADIUS[1], kind=0)
            self.homes.append((x, y))
        home_oases = list(self.oases)
        k = 0
        while len(self.oases) < C.OASIS_COUNT:
            self._new_oasis(fill=random.uniform(*C.OASIS_START_FILL),
                            cluster=self.clusters[k % len(self.clusters)])
            k += 1
        # POZZE D'ACQUA, al bordo di alcune oasi di ogni zona
        self.ponds = []
        for ci_, c in enumerate(self.clusters):
            near = [o for o in self.oases if math.hypot(o.x - c[0], o.y - c[1]) < C.CLUSTER_RADIUS * 1.2]
            homes_here = [o for o in home_oases if math.hypot(o.x - c[0], o.y - c[1]) < C.CLUSTER_RADIUS * 1.2]
            for n in range(C.PONDS_PER_CLUSTER):
                # la prima pozza è accanto all'oasi dove nasce la colonia
                o = homes_here[n] if n < len(homes_here) else random.choice(near)
                pr = random.uniform(*C.POND_RADIUS)
                a = random.uniform(0, 2 * math.pi)
                d = o.r + pr * 0.4
                px = min(max(o.x + math.cos(a) * d, pr), C.WORLD_W - pr)
                py = min(max(o.y + math.sin(a) * d, pr), C.WORLD_H - pr)
                self.ponds.append((px, py, pr))
        self.pond_arr = np.array(self.ponds)
        self.smell_w = C.WORLD_W // C.FOOD_SMELL_CELL
        self.smell_h = C.WORLD_H // C.FOOD_SMELL_CELL
        self._update_food_smell()

        self.move_scale = getattr(self, "move_scale", C.MOVE_SCALE)
        self.food_dirty = True     # il cibo è cambiato fuori dalla ricrescita (click)
        self.bacteria = []
        self.colonies = Colonies(self)
        self.protozoa = Protozoa(self)       # PREDATORI ESTERNI
        # le specialità più rare (cacciatrici di protozoi, nuotatrici) ci sono sempre
        specs = [x for x in C.SPECIALTIES if x not in C.SPECIALTIES_ALWAYS]
        random.shuffle(specs)
        specs = list(C.SPECIALTIES_ALWAYS) + specs
        specs = specs[:max(len(self.homes), 1)]
        random.shuffle(specs)
        if "nuotatrice" in specs:
            # la colonia nuotatrice nasce sulla riva del primo fiume
            specs.remove("nuotatrice")
            specs.insert(0, "nuotatrice")
        ncol = len(self.homes)
        per = C.COLONY_FOUNDERS if ncol > 1 else C.START_BACTERIA
        for k, (cx, cy) in enumerate(self.homes):
            hue = (k + 0.5) / ncol + random.uniform(-0.05, 0.05)
            spec = specs[k % len(specs)]
            col = self.colonies.found(hue % 1.0, spec)
            for _ in range(per):
                a, d = random.uniform(0, 2 * math.pi), random.uniform(0, 120)
                b = Bacterium(cx + math.cos(a) * d, cy + math.sin(a) * d)
                g = b.genome.genes
                g["hue"] = (hue + random.gauss(0, 0.01)) % 1.0
                gene = C.SPECIALTIES[spec]
                lo, hi, _ = C.GENES[gene]
                g[gene] = min(hi, g[gene] + C.SPECIALTY_BOOST * (hi - lo))
                b.colony = col.id
                self.bacteria.append(b)
            col.total = per
        # STRUMENTI: muri, eventi, storico completo
        self.walls = np.zeros((self.gw, self.gh), dtype=bool)
        self._make_rivers()
        self.has_walls = False
        self.walls_version = 0
        self.regions = False
        self.ponds_base = list(self.ponds)
        self.event = None          # evento ambientale in corso: {"nome", "ticks"}
        self.regrow_mult = 1.0
        self.water_mult = 1.0
        self.history_full = deque(maxlen=C.HISTORY_FULL_LEN)
        self.event_log = []        # (tick, nome) degli eventi accaduti
        self.sound_events = {"divisione": 0, "cattura": 0, "allarme": 0, "morte": 0}
        # AMBIENTE (campi chimici, temperatura, pH) e ALBERO DELLE SPECIE
        self.env = Environment(self)
        self.bio = Biology(self)             # BIOLOGIA REALE
        self.regrow_season = 1.0
        self.tree = SpeciesTree()
        for col in self.colonies.list:                 # una specie per colonia fondatrice
            members = [b for b in self.bacteria if b.colony == col.id]
            sid = self.tree.new_species(members[0], None, 0)
            for b in members:
                b.species = sid
            self.tree.species[sid]["total"] = len(members)
            self.tree.species[sid]["colony"] = col.id
        self.corpses = []       # cadaveri sul campo (Corpse)
        self.corpses_eaten = 0
        self.cannibalized = 0
        self.tick = 0
        self.carnivores = []
        self.births = 0
        self.deaths = {"fame": 0, "vecchiaia": 0, "predato": 0, "sete": 0}
        self.kin_shared = 0.0      # energia donata tra parenti
        # AI avanzata
        self._oasis_info = None    # riassunto delle oasi (per pianificare i viaggi)
        self.fights = 0            # lotte tra falchi
        self.yields = 0            # cessioni del cibo
        self.unmasked = 0          # bugiardi smascherati (fiducia persa)
        self.feigns = 0
        self.traps = 0             # catture fatte da appostati
        self.arena = False         # mondo usato per l'arena (niente eventi a caso)
        self.built = {}            # COSTRUZIONE: celle di muro costruite -> tick di scadenza
        self.farms = {}            # COSTRUZIONE: orti -> tick di scadenza
        self.walls_built = 0
        self.farms_sown = 0
        self.trades = 0            # SCAMBI di informazioni pagate
        self.river_crossings = 0   # FIUMI: attraversamenti riusciti
        self.teachings = 0         # CULTURA: lezioni da adulti a giovani
        self.iq = None             # INDICE DI INTELLIGENZA (100 = come all'inizio)
        self.iq_parts = None
        self.iq_base = None
        self.iq_food = 0.0
        self.iq_mark = None
        self.false_alarms = 0
        self.imitations = 0
        self.predators_born = 0
        self.history = deque(maxlen=C.HISTORY_LEN)  # (popolazione, cibo totale, predatori)
        self.prey_scent = np.zeros((self.sw, self.sh))
        self.danger_scent = np.zeros((self.sw, self.sh))
        self.cannibal_scent = np.zeros((self.sw, self.sh))
        self.natura = Natura(self)            # NATURA (secondo blocco di migliorie)

    # --- cibo ---------------------------------------------------------------
    def _cell(self, x, y):
        i = int(x // C.FOOD_CELL)
        j = int(y // C.FOOD_CELL)
        return min(max(i, 0), self.gw - 1), min(max(j, 0), self.gh - 1)

    def food_at(self, x, y):
        return float(self.food[self._cell(x, y)])

    def kind_at(self, x, y):
        """Tipo di cibo della cella (0 zuccheri, 1 proteine, 2 grassi)."""
        return int(self.food_kind[self._cell(x, y)])

    def taste_at(self, b, x, y):
        """Cibo "percepito" da b: quantità × quanto b gradisce quel tipo."""
        c = self._cell(x, y)
        f = float(self.food[c])
        return f * b.pref[int(self.food_kind[c])] if f else 0.0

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
    def _new_oasis(self, x=None, y=None, fill=0.0, radius=None, near=None, cluster=None, kind=None):
        """Crea un'oasi dentro una ZONA (cluster). Con `near` (un'oasi seccata)
        nasce nella zona più vicina a quel punto, ma ad almeno OASIS_JUMP[0]
        pixel da esso: un'area diversa ma nella stessa zona."""
        r = radius or random.uniform(*C.OASIS_RADIUS)
        if x is None:
            if cluster is None:
                ref = near or (C.WORLD_W / 2, C.WORLD_H / 2)
                cluster = min(self.clusters, key=lambda c: math.hypot(c[0] - ref[0], c[1] - ref[1]))
            for tries in range(400):
                a = random.uniform(0, 2 * math.pi)
                d = C.CLUSTER_RADIUS * math.sqrt(random.random())
                x = min(max(cluster[0] + math.cos(a) * d, r), C.WORLD_W - r)
                y = min(max(cluster[1] + math.sin(a) * d, r), C.WORLD_H - r)
                if near and math.hypot(x - near[0], y - near[1]) < C.OASIS_JUMP[0] and tries < 300:
                    continue
                spacing = C.OASIS_SPACING if tries < 300 else 0.3
                if all(math.hypot(x - o.x, y - o.y) > spacing * (r + o.r) for o in self.oases):
                    break
        self.oases.append(Oasis(self, x, y, r, fill, kind))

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
        carn = np.zeros(len(self.oases), dtype=int)
        if self.bacteria:
            pr = np.array([b.predator for b in self.bacteria])
            carn = inside[pr].sum(axis=0)
        for o, n, nc in zip(self.oases, counts, carn):
            o.bacteria = int(n)
            o.carn = int(nc)
            o.update_fill()
            if o.fill >= C.OASIS_MATURE:
                o.mature = True
        # oasi esaurite: si seccano (diventano deserto) e ne nasce una lontano
        for o in [o for o in self.oases if o.mature and o.fill < C.OASIS_DEPLETED]:
            self.oases.remove(o)
            self.oases_dried += 1
            self._new_oasis(near=(o.x, o.y))
        # ricrescita: tutta nell'oasi meno frequentata e più vuota
        # PIANIFICARE IL VIAGGIO: riassunto delle oasi per chi deve scegliere
        p = self.pond_arr
        ox = np.array([o.x for o in self.oases])
        oy = np.array([o.y for o in self.oases])
        pd = np.sqrt((ox[:, None] - p[None, :, 0]) ** 2 + (oy[:, None] - p[None, :, 1]) ** 2).min(axis=1)
        self._oasis_info = {"x": ox, "y": oy, "kind": np.array([getattr(o, "kind", 0) for o in self.oases]),
                            "food": np.array([o.fill * o.capacity for o in self.oases]),
                            "carn": np.array([getattr(o, "carn", 0) for o in self.oases], dtype=float),
                            "veg": np.array([o.bacteria - getattr(o, "carn", 0) for o in self.oases],
                                            dtype=float),
                            "pond": pd < C.PLAN_POND_NEAR}
        target = min(self.oases, key=lambda o: (o.bacteria, o.fill))
        target.grow(C.FOOD_REGROW_TOTAL * C.FOOD_UPDATE_EVERY * self.regrow_mult * self.regrow_season)
        if self.has_walls:
            self.food[self.walls] = 0.0      # sui muri non cresce niente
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

    # --- acqua ----------------------------------------------------------------
    def in_pond(self, x, y):
        for px, py, pr in self.ponds:
            dx, dy = px - x, py - y
            pr += C.WATER_SHORE          # si beve anche dalla riva
            if dx * dx + dy * dy < pr * pr:
                return True
        return False

    # --- FIUMI -----------------------------------------------------------------
    def _make_rivers(self):
        """Ogni fiume attraversa tutto il campo passando a metà strada tra le
        case di due colonie vicine (perpendicolare alla linea che le unisce),
        con anse. Celle d'acqua in self.river, direzione della corrente in
        self.flow (due componenti per cella)."""
        self.river = np.zeros((self.gw, self.gh), dtype=bool)
        self.flow = np.zeros((2, self.gw, self.gh), dtype=np.float32)
        self.river_lines = []
        P = C.COLONY_PER_CLUSTER
        pairs = [(self.homes[k], self.homes[k + 1]) for k in range(0, len(self.homes) - 1, P)][:C.RIVERS]
        while len(pairs) < C.RIVERS:          # fiumi in più: a caso
            a = (random.uniform(0, C.WORLD_W), random.uniform(0, C.WORLD_H))
            b = (a[0] + random.uniform(-1, 1), a[1] + random.uniform(-1, 1))
            pairs.append((a, b))
        n = C.FOOD_CELL
        half = C.RIVER_WIDTH / 2
        for (ax, ay), (bx, by) in pairs:
            mx, my = (ax + bx) / 2, (ay + by) / 2
            d = math.hypot(bx - ax, by - ay) or 1.0
            nx, ny = (bx - ax) / d, (by - ay) / d          # verso le due case
            ux, uy = -ny, nx                               # direzione del fiume
            L = math.hypot(C.WORLD_W, C.WORLD_H)
            ph1, ph2 = random.uniform(0, 6.3), random.uniform(0, 6.3)
            lam1, lam2 = random.uniform(2500, 4000), random.uniform(700, 1200)
            # le anse si annullano vicino al centro: il fiume resta tra le due case
            line = []
            t = -L
            while t <= L:
                fade = min(1.0, abs(t) / 3000.0)
                m = fade * C.RIVER_MEANDER * (0.75 * math.sin(t / lam1 + ph1) + 0.25 * math.sin(t / lam2 + ph2))
                x, y = mx + ux * t + nx * m, my + uy * t + ny * m
                if -half <= x <= C.WORLD_W + half and -half <= y <= C.WORLD_H + half:
                    line.append((x, y))
                t += n
            if len(line) < 2:
                continue
            self.river_lines.append(line)
            r = int(half // n) + 1
            for k in range(len(line)):
                x, y = line[k]
                x2, y2 = line[min(k + 1, len(line) - 1)]
                x1, y1 = line[max(k - 1, 0)]
                fx, fy = x2 - x1, y2 - y1
                fl = math.hypot(fx, fy) or 1.0
                ci, cj = int(x // n), int(y // n)
                i0, i1 = max(0, ci - r), min(self.gw, ci + r + 1)
                j0, j1 = max(0, cj - r), min(self.gh, cj + r + 1)
                if i0 >= i1 or j0 >= j1:
                    continue
                ii, jj = np.mgrid[i0:i1, j0:j1]
                inside = ((ii + 0.5) * n - x) ** 2 + ((jj + 0.5) * n - y) ** 2 <= half * half
                self.river[i0:i1, j0:j1] |= inside
                self.flow[0, i0:i1, j0:j1][inside] = fx / fl
                self.flow[1, i0:i1, j0:j1][inside] = fy / fl
        self.river_cells = np.nonzero(self.river)
        self.has_rivers = bool(self.river.any())
        self.food[self.river_cells] = 0.0

    def river_at(self, x, y):
        return self.has_rivers and bool(self.river[self._cell(x, y)])

    def flow_at(self, x, y):
        c = self._cell(x, y)
        return float(self.flow[0][c]), float(self.flow[1][c])

    # --- muri (pennelli e regioni isolate) ---------------------------------------
    def wall_at(self, x, y):
        return self.has_walls and bool(self.walls[self._cell(x, y)])

    def _set_pond_arr(self):
        self.pond_arr = np.array(self.ponds) if self.ponds else np.array([[-1e9, -1e9, 1.0]])

    def nearest_pond(self, x, y):
        p = self.pond_arr
        k = int(((p[:, 0] - x) ** 2 + (p[:, 1] - y) ** 2).argmin())
        return float(p[k, 0]), float(p[k, 1])

    def water_dir(self, x, y):
        """Direzione (unitaria) verso la pozza d'acqua più vicina."""
        p = self.pond_arr
        d2 = (p[:, 0] - x) ** 2 + (p[:, 1] - y) ** 2
        k = int(d2.argmin())
        dx, dy = p[k, 0] - x, p[k, 1] - y
        n = math.hypot(dx, dy) + 1e-9
        return dx / n, dy / n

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
            b.target_d2 = C.CARN_VIEW ** 2
            b.alt, b.alt_d2 = None, C.CARN_VIEW ** 2   # carnivoro più vicino (per i cannibali)
            # carnivoro visto (per i vegetariani): le vedette vedono più lontano
            view = C.SENTINEL_VIEW if b.is_sentinel else C.VEG_VIEW
            b.threat, b.threat_d2 = None, view * view
            # MIMETISMO: un carnivoro vede questo batterio solo più da vicino
            b.vis2 = (C.CARN_VIEW * (1.0 - C.CAMO_MAX * b.genome["camo"])) ** 2
            b.alarm_from = None
            b.pack = 0
            b.bumped = False
            b.crowd = []
            # OCCHI: cosa vede intorno (dx, dy, d², tipo); LINGUAGGIO: voci sentite
            b.seen = []
            g = b.genome
            # EVOLUZIONE DEI SENSI: portata degli occhi e dell'udito dai geni
            eye_k = 0.5 + g["eyesight"] if g["eyesight"] >= C.SENSE_MIN else 0.0
            b.eye_r2 = ((C.CARN_VIEW if b.predator else view) * eye_k) ** 2
            hear_k = 0.5 + g["hearing"] if g["hearing"] >= C.SENSE_MIN else 0.0
            b.hear_r2 = (C.VOICE_RADIUS * hear_k) ** 2
            b.heard_sum = b.heard_side_sum = 0.0
            b.heard_n = 0
        self._corpse_grid = defaultdict(list)
        for c in self.corpses:
            if c.alive:
                self._corpse_grid[(int(c.x // HASH_CELL), int(c.y // HASH_CELL))].append(c)
        # VISTA DEI CARNIVORI: guardano più lontano (CARN_VIEW), quindi più celle
        reach = int(math.ceil(C.CARN_VIEW / HASH_CELL))
        for a in self.bacteria:
            if not a.predator:
                continue
            gx, gy = int(a.x // HASH_CELL), int(a.y // HASH_CELL)
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1):
                    for b in grid.get((gx + dx, gy + dy), ()):
                        if b is a:
                            continue
                        d2 = (b.x - a.x) ** 2 + (b.y - a.y) ** 2
                        if not b.predator:
                            if d2 < b.vis2 and not a.fooled_by(b):
                                if d2 < a.target_d2:
                                    a.target, a.target_d2 = b, d2   # preda più vicina
                                if d2 < a.eye_r2:        # (un carnivoro cieco non vede coi raggi)
                                    a.seen.append((b.x - a.x, b.y - a.y, d2, EYE_FOOD))
                        else:
                            if a.cannibal and d2 < a.alt_d2:
                                a.alt, a.alt_d2 = b, d2             # carnivoro più vicino
                            if d2 < a.eye_r2:
                                kind = (EYE_FOOD if a.cannibal and not a.is_kin(b) else
                                        EYE_ENEMY if b.cannibal and not a.cannibal else EYE_MATE)
                                a.seen.append((b.x - a.x, b.y - a.y, d2, kind))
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
                    if d2 < a.hear_r2 and a.predator == b.predator and b.voice:
                        # LINGUAGGIO: sente la voce del vicino e da che parte arriva
                        d = math.sqrt(d2) + 1e-6
                        a.heard_sum += b.voice
                        a.heard_n += 1
                        a.heard_side_sum += abs(b.voice) * (math.cos(a.heading) * dy
                                                            - math.sin(a.heading) * dx) / d
                    if not a.predator:
                        hidden = b.lurking and d2 > a.eye_r2 * C.TRAP_HIDE ** 2
                        if b.predator and d2 < a.threat_d2 and not hidden:
                            a.threat, a.threat_d2 = b, d2   # un vegetariano vede un carnivoro
                        if d2 < a.eye_r2 and not hidden:
                            a.seen.append((dx, dy, d2, EYE_ENEMY if b.predator else EYE_MATE))
                    if a.predator and b.predator and d2 < C.PACK_RADIUS ** 2:
                        a.pack += 1
                    # raggio d'ingombro: la forma a bastoncello è lunga 1.5 raggi
                    min_d = (a.radius + b.radius) * C.BODY_SCALE
                    lunge = min_d * C.CATCH_REACH     # BALZO del carnivoro sulla preda
                    if d2 < lunge * lunge and a.can_eat(b):
                        if b.biofilm and random.random() < self._biofilm_shield(b):
                            a.digest = C.CARNIVORE_DIGEST // 4   # la matrice del biofilm lo respinge
                        else:
                            if a.lurking:
                                self.traps += 1
                            self._meal(a, a.devour(b))   # PREDAZIONE
                            a.log(self.tick, f"cattura e mangia #{b.id}")
                            self._learn_trap(a)
                            b.log(self.tick, f"viene mangiato da #{a.id}")
                            self.sound_events["cattura"] += 1
                            continue
                    if d2 < min_d * min_d and b.alive:
                        if (a.id < b.id and not a.predator and not b.predator
                                and not a.feign and not b.feign):
                            self._contest(a, b)   # FALCHI E COLOMBE
                        # SPECIALIZZAZIONE: il raccoglitore nutre il riproduttore
                        if (a.role == "raccoglitore" and b.role == "riproduttore"
                                and a.energy > 0.5 * a.max_energy):
                            a.energy -= C.FORAGER_GIVE
                            b.energy = min(b.max_energy, b.energy + C.FORAGER_GIVE)
                        # COOPERAZIONE TRA PARENTI: chi sta bene dona energia
                        # al parente sfinito che tocca
                        if (not a.predator and not b.predator
                                and a.energy > C.SHARE_GIVER * a.max_energy
                                and b.energy < C.SHARE_TAKER * b.max_energy
                                and not b.spore and a.is_kin(b)):
                            a.energy -= C.SHARE_AMOUNT
                            b.energy += C.SHARE_AMOUNT
                            self.kin_shared += C.SHARE_AMOUNT
                            if b.energy - C.SHARE_AMOUNT < 1:
                                a.log(self.tick, f"dona energia al parente #{b.id}")
                                b.log(self.tick, f"riceve energia dal parente #{a.id}")
                        # TRASFERIMENTO GENICO ORIZZONTALE: a contatto, a volte
                        # a riceve da b una copia di un gene (come un plasmide)
                        if (a.predator == b.predator and not a.spore and not b.spore
                                and random.random() < C.HGT_RATE * (
                                    1.0 if a.colony == b.colony else C.HGT_FOREIGN)):
                            name = random.choice(HGT_GENES)
                            a.genome.genes[name] = b.genome.genes[name]
                            a.hgt += 1
                            self.env.hgt += 1
                        # SIRINGA MOLECOLARE (T6SS) contro le colonie nemiche
                        if (a.colony != b.colony and not a.predator and not b.predator
                                and a.genome["t6ss"] > 0.05 and not b.spore
                                and not self.colonies.allied(a.colony, b.colony)):
                            self.natura.syringe(a, b)
                        # INCROCI TRA COLONIE (coniugazione con il pilo)
                        if (a.colony != b.colony and not a.predator and not b.predator
                                and a.mate is None and not a.spore and not b.spore
                                and random.random() < C.CONJ_RATE * a.genome["pilus"] * b.genome["pilus"]
                                * (1.0 - C.CAPSULE_PILUS * max(a.genome["capsule"], b.genome["capsule"]))
                                * (C.CONJ_ALLY if self.colonies.allied(a.colony, b.colony) else 1.0)):
                            self.colonies.conjugate(a, b)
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
            if a.heard_n:
                a.heard = a.heard_sum / a.heard_n
                a.heard_side = max(-1.0, min(1.0, a.heard_side_sum))
            else:
                a.heard = a.heard_side = 0.0

    def _contest(self, a, b):
        """FALCHI E COLOMBE: due vegetariani si contendono lo stesso cibo.
        Falco contro colomba: la colomba cede. Due falchi: lottano (costa
        energia a entrambi) e il più debole se ne va. Due colombe: si dividono
        il cibo. I parenti non litigano."""
        t = self.tick
        if (a.yield_t or b.yield_t or t - a.contest_t < C.CONTEST_EVERY
                or t - b.contest_t < C.CONTEST_EVERY or a.dormant or b.dormant
                or a.spore or b.spore or self.food_at(a.x, a.y) < C.CONTEST_FOOD
                or a.is_kin(b) or (a.allies and b.id in a.allies)
                or (a.colony != b.colony and self.colonies.allied(a.colony, b.colony))):
            return                                   # parenti e alleati non litigano
        a.contest_t = b.contest_t = t
        ha, hb = a.is_hawk, b.is_hawk
        if a.colony != b.colony:
            # COLONIE RIVALI: anche le colombe difendono il cibo dagli stranieri
            ha = ha or random.random() < 0.5
            hb = hb or random.random() < 0.5
        if not ha and not hb:
            return                                   # due colombe: si dividono il cibo
        if ha and hb:
            # due falchi: lotta
            a.energy -= C.FIGHT_COST
            b.energy -= C.FIGHT_COST
            self.fights += 1
            sa = a.energy * a.radius * random.uniform(0.7, 1.3)
            sb = b.energy * b.radius * random.uniform(0.7, 1.3)
            winner, loser = (a, b) if sa >= sb else (b, a)
            loser.log(t, f"lotta per il cibo con il falco #{winner.id} e perde")
            winner.log(t, f"lotta per il cibo con #{loser.id} e vince")
        else:
            winner, loser = (a, b) if ha else (b, a)
            loser.log(t, f"cede il cibo al falco #{winner.id}")
        loser.yield_t = C.YIELD_TICKS
        loser.heading = math.atan2(loser.y - winner.y, loser.x - winner.x)
        self.yields += 1

    def _learn_trap(self, a):
        """TRAPPOLE: una cattura vicino a una pozza insegna il posto. Il
        carnivoro (se ha il gene dell'agguato) ci tornerà ad aspettare."""
        p = self.pond_arr
        d2 = (p[:, 0] - a.x) ** 2 + (p[:, 1] - a.y) ** 2
        k = int(d2.argmin())
        px, py, pr = p[k]
        d = math.sqrt(d2[k])
        if d < pr + C.TRAP_POND_DIST:
            edge = pr + C.WATER_SHORE * 0.5
            ux, uy = (a.x - px) / (d + 1e-6), (a.y - py) / (d + 1e-6)
            new = a.trap is None
            a.trap = (px + ux * edge, py + uy * edge, self.tick)
            if new and a.is_trapper:
                a.log(self.tick, "impara che vicino a quella pozza si caccia bene")

    def _eyes(self):
        """OCCHI VERI: per ogni batterio 8 raggi intorno al corpo. Ogni raggio
        guarda in 3 punti (vicino, medio, lontano) cibo, acqua e muri, e
        riceve i batteri visti in quella direzione. Vince la cosa più vicina."""
        bs = self.bacteria
        n = len(bs)
        if not n:
            return
        R = C.EYE_RAYS
        bx = np.array([b.x for b in bs])
        by = np.array([b.y for b in bs])
        hd = np.array([b.heading for b in bs])
        view = np.sqrt(np.array([b.eye_r2 for b in bs]))
        pred = np.array([b.predator for b in bs])
        ang = hd[:, None] + np.arange(R)[None, :] * (2 * math.pi / R)          # (n, R)
        frac = np.array([1 / 3, 2 / 3, 1.0])
        px = bx[:, None, None] + np.cos(ang)[:, :, None] * view[:, None, None] * frac   # (n, R, 3)
        py = by[:, None, None] + np.sin(ang)[:, :, None] * view[:, None, None] * frac
        closeness = (1.0 - frac + 1 / 3)[None, None, :]                           # 1, .67, .33
        close = np.zeros((n, R, 5))
        # muri e bordo del campo
        out = (px < 0) | (px >= C.WORLD_W) | (py < 0) | (py >= C.WORLD_H)
        ii = np.clip((px // C.FOOD_CELL).astype(int), 0, self.gw - 1)
        jj = np.clip((py // C.FOOD_CELL).astype(int), 0, self.gh - 1)
        wall = out
        if self.has_walls:
            wall = wall | self.walls[ii, jj]
        if self.has_rivers:
            # FIUMI: chi non sa nuotare li vede come un muro, i nuotatori come acqua
            riv = self.river[ii, jj]
            swim = np.array([b.swim_power() >= C.SWIM_SAFE for b in bs])
            wall = wall | (riv & ~swim[:, None, None])
            close[:, :, EYE_WATER] = ((riv & swim[:, None, None]) * closeness).max(axis=2)
        close[:, :, EYE_WALL] = (wall * closeness).max(axis=2)
        # cibo (solo per i vegetariani: il cibo dei carnivori sono le prede)
        food = (self.food[ii, jj] > C.EYE_FOOD_MIN) & ~pred[:, None, None]
        close[:, :, EYE_FOOD] = (food * closeness).max(axis=2)
        # acqua: si controllano solo i batteri vicini a una pozza
        p = self.pond_arr
        d2 = (bx[:, None] - p[None, :, 0]) ** 2 + (by[:, None] - p[None, :, 1]) ** 2
        k = d2.argmin(axis=1)
        near = np.sqrt(d2[np.arange(n), k]) < p[k, 2] + view + C.WATER_SHORE
        if near.any():
            idx = np.flatnonzero(near)
            pk = p[k[idx]]
            wet = ((px[idx] - pk[:, 0, None, None]) ** 2 + (py[idx] - pk[:, 1, None, None]) ** 2
                   < (pk[:, 2, None, None]) ** 2)
            close[idx, :, EYE_WATER] = np.maximum(close[idx, :, EYE_WATER], (wet * closeness).max(axis=2))
        # batteri visti (dai vicini raccolti negli urti e nella vista dei carnivori)
        step = 2 * math.pi / R
        for k_, b in enumerate(bs):
            if not b.seen:
                continue
            v = view[k_]
            if v <= 0:
                continue
            for dx, dy, dd, kind in b.seen:
                rel = math.atan2(dy, dx) - b.heading
                ray = int(round(rel / step)) % R
                c = 1.0 - math.sqrt(dd) / v * (2 / 3)        # 1 vicino ... 0.33 al limite
                if c > close[k_, ray, kind]:
                    close[k_, ray, kind] = c
        # vince la cosa più vicina; a parità il nemico (il codice più forte)
        codes = EYE_CODES[None, None, :]
        score = close + 0.01 * np.abs(codes) * (close > 0)
        kind = score.argmax(axis=2)
        best = np.take_along_axis(close, kind[:, :, None], axis=2)[:, :, 0]
        val = best * EYE_CODES[kind]
        kind = np.where(best > 0, kind, -1)
        for k_, b in enumerate(bs):
            b.eyes = tuple(val[k_].tolist())
            b.eye_kind = tuple(kind[k_].tolist())

    # --- PIANIFICARE IL VIAGGIO -------------------------------------------------
    def plan_trip(self, b):
        """Sceglie l'oasi verso cui viaggiare. Punteggio = cibo / (distanza +
        PLAN_DIST0), ridotto da carnivori e affollamento; se l'energia o
        l'acqua non bastano per arrivarci, l'oasi vale molto meno. Un
        carnivoro invece cerca le oasi con più vegetariani e meno concorrenti."""
        oa = self._oasis_info
        if oa is None or not len(oa["x"]):
            return None
        d = np.hypot(oa["x"] - b.x, oa["y"] - b.y)
        if b.predator:
            score = oa["veg"] / (d + C.PLAN_DIST0) / (1.0 + oa["carn"] * C.PLAN_DANGER)
        else:
            # RICERCA DEL CIBO MIGLIORE: l'oasi vale quanto il suo cibo rende a lui
            score = (oa["food"] * np.asarray(b.pref)[oa["kind"]] / (d + C.PLAN_DIST0) / (1.0 + oa["carn"] * C.PLAN_DANGER)
                     / (1.0 + oa["veg"] / C.PLAN_CROWD))
        # energia: quanti tick per arrivare e quanto costa il viaggio
        g = b.genome
        k = C.CARNIVORE_SPEED_FACTOR if b.predator else 1.0
        v = max(0.05, g["max_speed"] * self.move_scale * C.PLAN_SPEED * k)
        ticks = d / v
        km = C.CARNIVORE_METABOLISM if b.predator else 1.0
        move = km * C.MOVE_COST * v * v * b.radius
        need = ticks * (b.metabolism() - km * C.MOVE_COST * (b.vx ** 2 + b.vy ** 2) * b.radius + move)
        score = np.where(need * C.PLAN_MARGIN > b.energy, score * 0.1, score)
        # acqua: se non basta per il viaggio, valgono solo le oasi con una pozza vicina
        water_left = b.water - ticks * C.WATER_LOSS * self.water_mult
        score = np.where((water_left < C.WATER_URGENT) & ~oa["pond"], score * 0.2, score)
        # FIUMI: chi non sa nuotare evita le oasi oltre il fiume
        if self.has_rivers and b.swim_power() < C.SWIM_SAFE:
            f = np.linspace(0.1, 0.9, 9)[None, :]
            px = b.x + (oa["x"][:, None] - b.x) * f
            py = b.y + (oa["y"][:, None] - b.y) * f
            ii = np.clip((px // C.FOOD_CELL).astype(int), 0, self.gw - 1)
            jj = np.clip((py // C.FOOD_CELL).astype(int), 0, self.gh - 1)
            across = self.river[ii, jj].any(axis=1)
            score = np.where(across, score * C.RIVER_PLAN_PENALTY, score)
        i = int(score.argmax())
        if score[i] <= 0:
            return None
        return (float(oa["x"][i]), float(oa["y"][i]))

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
            best, best_d2 = None, C.CARN_VIEW ** 2
            reach = int(math.ceil(C.CARN_VIEW / HASH_CELL))
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1):
                    for c in self._corpse_grid.get((gx + dx, gy + dy), ()):
                        if not c.alive:
                            continue
                        d2 = (c.x - a.x) ** 2 + (c.y - a.y) ** 2
                        touch = (a.radius + c.radius) * C.BODY_SCALE
                        if d2 < touch * touch:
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
        """ALLARME DEI VEGETARIANI. Chi vede un carnivoro (entro VEG_VIEW) dà
        l'allarme; i compagni entro ALARM_RADIUS lo ricevono un po' più debole e
        lo ripetono al tick dopo, fino a ALARM_HOPS passaggi: l'allarme si
        propaga a ondate. Ogni allarmato sa da che parte sta il pericolo."""
        R = C.ALARM_RADIUS
        r2 = R * R
        grid = defaultdict(list)
        for v in self.bacteria:
            if v.predator:
                continue
            chk = v.alarm_check
            if chk is not None:
                # FIDUCIA: l'allarme ricevuto era vero? Lo si scopre se nel
                # frattempo si vede o si sente davvero un carnivoro
                origin, deadline, ok = chk
                if not ok and (v.threat is not None or self.danger_at(v.x, v.y) > 0.15):
                    ok = True
                    v.alarm_check = (origin, deadline, True)
                if self.tick >= deadline:
                    v.alarm_check = None
                    if v.trust is None:
                        v.trust = {}
                    old = v.trust.pop(origin, 1.0)
                    new = min(1.0, old + C.TRUST_UP) if ok else max(0.0, old - C.TRUST_DOWN)
                    v.trust[origin] = new
                    if len(v.trust) > C.TRUST_MEMORY:
                        v.trust.pop(next(iter(v.trust)))
                    if old >= C.TRUST_IGNORE > new:
                        self.unmasked += 1
                        v.log(self.tick, f"non si fida più degli allarmi di #{origin}")
            if v.threat is not None:
                if v.alarm < 0.5:
                    v.log(self.tick, f"vede il carnivoro #{v.threat.id} e dà l'allarme")
                    self.sound_events["allarme"] += 1
                # MODELLO DEGLI ALTRI: il pericolo è dove il carnivoro STA ANDANDO
                k = v.genome["foresight"] * C.FORESIGHT_TICKS * 0.5
                v.alarm, v.alarm_hops = 1.0, 0
                v.alarm_x = v.threat.x + v.threat.vx * k
                v.alarm_y = v.threat.y + v.threat.vy * k
                v.alarm_origin = v.id
            elif v.liar:
                # FALSO ALLARME: "c'è un carnivoro qui dietro!" (non è vero)
                v.alarm, v.alarm_hops = C.DECEIT_TRUST, 0
                v.alarm_origin = v.id
            else:
                v.alarm *= C.ALARM_FADE      # l'allarme si spegne piano piano
            if v.alarm >= C.ALARM_MIN and v.alarm_hops < C.ALARM_HOPS + 1:
                grid[(int(v.x // R), int(v.y // R))].append(v)
        for v in self.bacteria:
            if v.predator or v.threat is not None:
                continue
            gx, gy = int(v.x // R), int(v.y // R)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for s in grid.get((gx + dx, gy + dy), ()):
                        if s is v or s.alarm_hops >= C.ALARM_HOPS + 1:
                            continue
                        # (prima i controlli veloci: forza massima e distanza)
                        if (min(1.0, s.alarm * (C.ALARM_RELAY + C.KIN_ALARM_BONUS + C.ALLY_ALARM_BONUS)) <= v.alarm
                                or (s.x - v.x) ** 2 + (s.y - v.y) ** 2 >= r2):
                            continue
                        kin = s.is_kin(v)
                        if s.liar and kin:
                            continue        # i parenti non si lasciano ingannare
                        bonus = (C.KIN_ALARM_BONUS if kin else 0.0) + (
                            C.ALLY_ALARM_BONUS if (v.allies and s.id in v.allies) or (
                                s.colony != v.colony and self.colonies.allied(s.colony, v.colony))
                            else 0.0)
                        heard = min(1.0, s.alarm * (C.ALARM_RELAY + bonus))
                        if v.trust:
                            # FIDUCIA: chi ha già dato falsi allarmi viene creduto meno
                            t = v.trust.get(s.alarm_origin, 1.0)
                            if t < C.TRUST_IGNORE:
                                continue
                            heard *= t
                        if heard < v.hunger * C.HUNGER_BRAVE:
                            continue        # FAME: un affamato ignora gli allarmi deboli
                        if heard > v.alarm:
                            v.alarm, v.alarm_x, v.alarm_y = heard, s.alarm_x, s.alarm_y
                            v.alarm_hops = s.alarm_hops + 1
                            v.alarm_from = s
                            v.alarm_origin = s.alarm_origin
                            if v.alarm_check is None and s.alarm_origin is not None:
                                v.alarm_check = (s.alarm_origin, self.tick + C.TRUST_CHECK, False)

    # --- strumenti: muri, regioni, pennelli, eventi -------------------------------
    def unstick(self, b):
        """Un batterio finito dentro un muro viene spostato nel punto libero più vicino."""
        for d in range(C.FOOD_CELL, 20 * C.FOOD_CELL, C.FOOD_CELL):
            for k in range(8):
                a = k * math.pi / 4
                x, y = b.x + math.cos(a) * d, b.y + math.sin(a) * d
                if 0 < x < C.WORLD_W and 0 < y < C.WORLD_H and not self.wall_at(x, y):
                    b.x, b.y = x, y
                    return

    def paint_walls(self, x, y, radius, on=True):
        ci, cj = self._cell(x, y)
        n = max(1, int(radius // C.FOOD_CELL))
        i0, i1 = max(ci - n, 0), min(ci + n + 1, self.gw)
        j0, j1 = max(cj - n, 0), min(cj + n + 1, self.gh)
        ii, jj = np.ogrid[i0:i1, j0:j1]
        disk = (ii - ci) ** 2 + (jj - cj) ** 2 <= n * n
        if on:
            self.walls[i0:i1, j0:j1] |= disk
            self.food[i0:i1, j0:j1][disk] = 0.0
            self.food_dirty = True
        else:
            self.walls[i0:i1, j0:j1] &= ~disk
        self.has_walls = bool(self.walls.any())
        self.walls_version += 1

    def _region_lines(self):
        w = C.REGION_WALL
        mi, mj = self.gw // 2, self.gh // 2
        return (slice(mi - w // 2, mi - w // 2 + w), slice(None)), (slice(None), slice(mj - w // 2, mj - w // 2 + w))

    def toggle_regions(self):
        """ESPERIMENTI SEPARATI: due muri a croce dividono il campo in 4 regioni."""
        self.regions = not self.regions
        for sl in self._region_lines():
            self.walls[sl] = self.regions
            if self.regions:
                self.food[sl] = 0.0
        self.has_walls = bool(self.walls.any())
        self.walls_version += 1
        self.food_dirty = True
        if self.regions:
            for b in self.bacteria:
                if self.wall_at(b.x, b.y):
                    self.unstick(b)

    def region_counts(self):
        """Batteri in ognuna delle 4 regioni (NO, NE, SO, SE)."""
        hx, hy = C.WORLD_W / 2, C.WORLD_H / 2
        out = {"reg_NO": 0, "reg_NE": 0, "reg_SO": 0, "reg_SE": 0}
        for b in self.bacteria:
            key = "reg_" + ("N" if b.y < hy else "S") + ("O" if b.x < hx else "E")
            out[key] += 1
        return out

    def add_oasis(self, x, y):
        self._new_oasis(x, y, fill=1.0, radius=C.BRUSH_OASIS_RADIUS)
        self.food_dirty = True
        self._update_food_smell()

    def add_pond(self, x, y, r=C.BRUSH_POND_RADIUS):
        self.ponds.append((x, y, r))
        self.ponds_base.append((x, y, r))
        self._set_pond_arr()

    def erase(self, x, y, radius):
        """Gomma: toglie muri, tossine, rifiuti e pozze nel raggio."""
        self.paint_walls(x, y, radius, on=False)
        i, j = self.env.cell(x, y)
        self.env.toxin[i, j] = 0.0
        self.env.waste[i, j] = 0.0
        keep = [p for p in self.ponds_base if math.hypot(p[0] - x, p[1] - y) > radius + p[2] * 0.5]
        if len(keep) != len(self.ponds_base):
            self.ponds_base = keep
            self.ponds = list(keep)
            self._set_pond_arr()

    def add_toxin(self, x, y, amount=C.BRUSH_TOXIN):
        i, j = self.env.cell(x, y)
        self.env.toxin[i, j] += amount

    EVENTS = ["siccità", "glaciazione", "inondazione", "pioggia di antibiotici",
              "pioggia", "ondata di calore", "fioritura", "metalli pesanti"]

    def start_event(self, name=None):
        """EVENTI AMBIENTALI: siccità, glaciazione, inondazione, antibiotici."""
        self._end_event()
        name = name or random.choice(self.EVENTS)
        self.event = {"nome": name, "ticks": C.EVENT_TICKS, "inizio": self.tick}
        if name == "siccità":
            self.regrow_mult = C.DROUGHT_REGROW
            self.water_mult = C.DROUGHT_WATER
        elif name == "glaciazione":
            self.env.temp = np.clip(self.env.temp_base - C.ICE_AGE_COLD, 0.0, 1.0)
        elif name == "inondazione":
            self.ponds = [(x, y, r * C.FLOOD_PONDS) for x, y, r in self.ponds_base]
            self._set_pond_arr()
            for o in random.sample(self.oases, max(1, len(self.oases) // 3)):
                self.food[o.i0:o.i1, o.j0:o.j1] *= C.FLOOD_WASH
            self.food_dirty = True
        elif name == "pioggia":
            # PIOGGIA: tutti bevono, le pozze si allargano
            for b in self.bacteria:
                b.water = 1.0
            self.ponds = [(x, y, r * C.RAIN_PONDS) for x, y, r in self.ponds_base]
            self._set_pond_arr()
            self.event["ticks"] = C.RAIN_TICKS
            for o in self.oases:
                o.grow(C.RAIN_PULSE)                   # la pioggia fa fiorire le oasi
            self.food_dirty = True
        elif name == "ondata di calore":
            self.event["ticks"] = C.HEATWAVE_TICKS     # (la temperatura la alza biology.py)
        elif name == "fioritura":
            # FIORITURA: alcune oasi si riempiono di colpo
            for o in random.sample(self.oases, min(len(self.oases), C.BLOOM_OASES)):
                o.grow(1e9)                         # piena fino all'orlo
            self.food_dirty = True
            self.event["ticks"] = 200
        elif name == "metalli pesanti":
            # INQUINAMENTO: una zona fertile si riempie di metalli tossici
            cx, cy = random.choice(self.clusters)
            i, j = self.env.cell(cx, cy)
            r = C.METAL_RADIUS
            self.env.toxin[max(0, i - r):i + r, max(0, j - r):j + r] += C.METAL_TOXIN
            self.event["ticks"] = 300
        else:
            self.env.toxin += C.ANTIBIOTIC_RAIN
            self.event["ticks"] = 300
        self.event_log.append((self.tick, name))
        return name

    def _end_event(self):
        if self.event is None:
            return
        self.regrow_mult = self.water_mult = 1.0
        self.env.temp = self.env.temp_base.copy()
        self.ponds = list(self.ponds_base)
        self._set_pond_arr()
        self.event = None

    def _events(self):
        if self.event is not None:
            self.event["ticks"] -= 1
            if self.event["ticks"] <= 0:
                self._end_event()
        elif not self.arena and random.random() < C.EVENT_CHANCE:
            self.start_event()

    def social(self, b):
        """Comportamenti sociali valutati ogni ENV_UPDATE_EVERY tick."""
        # IMITAZIONE: un giovane copia un po' il cervello del vicino più in forma
        if b.age < C.IMITATE_AGE and b.crowd and random.random() < C.IMITATE_CHANCE:
            mine = b.energy / b.max_energy
            best, best_f = None, mine + 0.1
            for o in b.crowd:
                if o.predator == b.predator and o.alive and not o.dormant:
                    f = o.energy / o.max_energy
                    if f > best_f:
                        best, best_f = o, f
            if best is not None:
                b.genome.brain.imitate(best.genome.brain, C.IMITATE_RATE)
                self.imitations += 1
                if b.age < 2 * C.ENV_UPDATE_EVERY + 1 or random.random() < 0.1:
                    b.log(self.tick, f"imita il vicino #{best.id}, più in forma")
        # INGANNO: sul cibo e con tanti vicini, un bugiardo lancia un falso allarme
        if (not b.predator and not b.liar and b.neighbors >= 2 and b.food_prev > C.DECEIT_FOOD
                and random.random() < C.DECEIT_RATE * b.genome["deceit"]):
            b.liar = 3 * C.ENV_UPDATE_EVERY
            b.log(self.tick, "lancia un falso allarme per restare solo sul cibo")
            a = random.uniform(0, 2 * math.pi)
            b.alarm_x, b.alarm_y = b.x + math.cos(a) * 25, b.y + math.sin(a) * 25
            self.false_alarms += 1
        self._social_more(b)

    def _social_more(self, b):
        """Le altre idee "sociali": gioco, cultura, specializzazione,
        scambio, costruzione."""
        crowd = b.crowd
        # GIOCO: un giovane vicino a un adulto parente si allena al sicuro
        b.playing = (b.age < C.PLAY_AGE and any(
            o.age > C.PLAY_AGE and o.alive and o.is_kin(b)
            and (o.x - b.x) ** 2 + (o.y - b.y) ** 2 < C.PLAY_RADIUS ** 2 for o in crowd))
        # CULTURA: un adulto insegna a un giovane vicino quello che ha imparato
        if (b.age > C.TEACH_AGE and crowd and b.energy > 0.5 * b.max_energy
                and random.random() < C.TEACH_CHANCE):
            young = [o for o in crowd if o.age < C.IMITATE_AGE and o.predator == b.predator
                     and o.alive and not o.dormant]
            if young:
                o = random.choice(young)
                o.genome.brain.learn_from(b.genome.brain, C.TEACH_RATE)
                self.teachings += 1
                if random.random() < 0.2:
                    o.log(self.tick, f"impara da #{b.id}")
        if b.predator:
            return
        # SPECIALIZZAZIONE nel biofilm: ruolo scelto dal bisogno e dalla casta
        if b.biofilm:
            c = b.genome["caste"]
            ef = b.energy / b.max_energy
            danger = max(b.fear, b.alarm)
            scores = {"raccoglitore": (1.0 - c) * (0.5 + b.hunger),
                      "riproduttore": (1.0 - abs(c - 0.5) * 2) * (0.5 + ef),
                      "difensore": c * (0.3 + 2 * danger)}
            role = max(scores, key=scores.get)
            if role != b.role:
                b.log(self.tick, f"nel biofilm fa il {role}")
            b.role = role
        else:
            b.role = None
        # TRADIZIONE e SCAMBIO: chi sa dove c'è cibo lo racconta ai parenti
        # gratis; agli altri lo vende (e diventano alleati)
        if (b.food_mem is None and crowd and b.hunger > C.TRADE_HUNGER
                and b.energy > 2 * C.TRADE_PRICE):
            for o in crowd:
                if o.predator or o.food_mem is None or not o.alive or o.dormant:
                    continue
                if o.is_kin(b):
                    if random.random() < C.PLACE_SHARE * C.ENV_UPDATE_EVERY:
                        b.food_mem = o.food_mem
                        b.log(self.tick, f"il parente #{o.id} gli racconta dove c'è cibo")
                    break
                b.energy -= C.TRADE_PRICE
                o.energy = min(o.max_energy, o.energy + C.TRADE_PRICE)
                b.food_mem = o.food_mem
                for x, y in ((b, o), (o, b)):
                    if x.allies is None:
                        x.allies = []
                    if y.id not in x.allies:
                        x.allies.append(y.id)
                        if len(x.allies) > C.ALLY_MAX:
                            x.allies.pop(0)
                self.trades += 1
                b.log(self.tick, f"compra da #{o.id} la posizione del cibo: alleati")
                break
        # COSTRUZIONE (solo chi ha il gene del costruttore)
        if b.genome["builder"] > 0.5 and random.random() < C.BUILD_CHANCE:
            if b.threat is not None and b.energy > 3 * C.BUILD_COST:
                # muro di matrice tra sé e il carnivoro
                dx, dy = b.threat.x - b.x, b.threat.y - b.y
                d = math.hypot(dx, dy) + 1e-6
                if self.build_wall(b.x + dx / d * C.BUILD_DIST, b.y + dy / d * C.BUILD_DIST):
                    b.energy -= C.BUILD_COST
                    b.log(self.tick, "costruisce un muro contro il carnivoro")
            elif (b.energy > C.FARM_ENERGY * b.max_energy and len(self.farms) < C.FARM_LIMIT
                  and self.food_at(b.x, b.y) < C.FARM_FOOD
                  and self.env.chemo_at(b.x, b.y) > C.FARM_NEAR):
                c = self._cell(b.x, b.y)
                if c not in self.farms and not self.walls[c]:
                    self.farms[c] = self.tick + C.FARM_TICKS
                    self.farms_sown += 1
                    b.energy -= C.FARM_COST
                    b.log(self.tick, "semina un orto")

    def _biofilm_shield(self, b):
        """Protezione del biofilm: cresce con i difensori vicini."""
        n = sum(1 for o in b.crowd if o.role == "difensore")
        if b.role == "difensore":
            n += 1
        return min(C.DEFENDER_MAX, C.BIOFILM_PROTECTION + C.DEFENDER_SHIELD * n)

    def build_wall(self, x, y):
        """COSTRUZIONE: un pezzo di muro di matrice che dura BUILD_WALL_TICKS."""
        if not (0 <= x < C.WORLD_W and 0 <= y < C.WORLD_H):
            return False
        c = self._cell(x, y)
        if self.walls[c] or self.in_pond(x, y):
            return False
        self.walls[c] = True
        self.has_walls = True
        self.built[c] = self.tick + C.BUILD_WALL_TICKS
        self.walls_built += 1
        self._walls_dirty = True
        return True

    def _constructions(self):
        """Muri costruiti che si sgretolano e orti che crescono."""
        t = self.tick
        gone = [c for c, end in self.built.items() if end <= t]
        for c in gone:
            del self.built[c]
            self.walls[c] = False
        if gone or getattr(self, "_walls_dirty", False):
            self.has_walls = bool(self.walls.any())
            self.walls_version += 1
            self._walls_dirty = False
        for c in [c for c, end in self.farms.items() if end <= t]:
            del self.farms[c]
        for c in self.farms:
            v = self.food[c]
            if v < C.FARM_MAX:
                self.food[c] = min(C.FARM_MAX, v + C.FARM_GROW * C.FOOD_UPDATE_EVERY)
        if self.farms:
            self.food_dirty = True

    def _measure_iq(self):
        """INDICE DI INTELLIGENZA: quattro misure del comportamento, confrontate
        con la prima misura (= 100):
          cibo     energia ricavata dal cibo per vegetariano per tick
          fuga     carnivori avvistati per ogni vegetariano mangiato
          caccia   prede per carnivoro per 1000 tick
          previsione  1 − sorpresa media"""
        veg = sum(1 for b in self.bacteria if not b.predator)
        carn = len(self.bacteria) - veg
        now = {"cibo": self.iq_food, "pred": self.deaths.get("predato", 0),
               "avvistati": self.sound_events["allarme"], "tick": self.tick}
        last = self.iq_mark
        self.iq_mark = now
        self.iq_food = 0.0
        if last is None or not veg:
            return
        dt = max(1, now["tick"] - last["tick"])
        eaten = now["pred"] - last["pred"]
        seen = now["avvistati"] - last["avvistati"]
        parts = {"cibo": now["cibo"] / dt / veg,
                 "fuga": (seen + 1) / (eaten + 1),
                 "caccia": eaten / dt / max(1, carn) * 1000,
                 "previsione": max(0.0, 1.0 - C.SURPRISE_SCALE * sum(
                     b.surprise for b in self.bacteria) / len(self.bacteria))}
        if self.iq_base is None:
            if carn and eaten:                 # serve una base con un po' di caccia
                self.iq_base = parts
            return
        rel = {k: min(3.0, v / self.iq_base[k]) if self.iq_base[k] > 1e-9 else 1.0
               for k, v in parts.items()}
        self.iq_parts = rel
        self.iq = 100.0 * sum(rel.values()) / len(rel)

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
        if self.tick % C.ENV_UPDATE_EVERY == 1 or self.tick == 1:
            self.env.update()       # campi chimici ed effetti sui batteri
            self.tree.count(self.bacteria, self.tick)
        if self.bacteria:
            # 1) tutti percepiscono, 2) tutti i cervelli pensano insieme, 3) tutti agiscono
            X = np.array([b.sense(self) for b in self.bacteria])
            brains = [b.genome.brain for b in self.bacteria]
            # APPRENDIMENTO: ognuno prova piccole variazioni sulle uscite
            noise = np.random.normal(0.0, C.LEARN_NOISE, (len(brains), genome_mod.N_OUT))
            # GIOCO: chi si allena prova variazioni più grandi
            play = np.array([b.playing for b in self.bacteria])
            if play.any():
                noise[play] *= C.PLAY_NOISE
            # ATTENZIONE sugli occhi e CELLE DI MEMORIA (cervello ricorrente)
            cells, A = genome_mod.attention_and_cells(brains, X)
            focus = A.argmax(axis=1)
            out, H = think_all(brains, X, noise, with_hidden=True)
            decisions = out.tolist()
            T = noise[:, :, None] * H[:, None, :]      # tracce: variazione × neurone
            ma, mb = genome_mod.MEM_NEURONS
            learn_now = self.tick % C.LEARN_EVERY == 0
            # PREVEDERE IL FUTURO: confronta i sensi di adesso con quelli
            # previsti al tick prima; l'errore è la sorpresa e insegna a prevedere
            n = len(self.bacteria)
            zero_p = np.zeros(len(genome_mod.PREDICT))
            zero_h = np.zeros(genome_mod.N_HID)
            PP = np.array([b.pred if b.pred is not None else zero_p for b in self.bacteria])
            HP = np.array([b.h_prev if b.h_prev is not None else zero_h for b in self.bacteria])
            has = np.array([b.pred is not None for b in self.bacteria])
            err = (X[:, genome_mod.PREDICT] - PP) * has[:, None]
            dW = C.PREDICT_RATE * err[:, :, None] * HP[:, None, :]
            surprise = np.abs(err).mean(axis=1)
            W3 = np.stack([b.w3 for b in brains])
            pred_next = np.einsum("nij,nj->ni", W3 + dW, H)
            for k, (b, d) in enumerate(zip(self.bacteria, decisions)):
                b.mem = (float(H[k, ma]), float(H[k, mb]))   # MEMORIA a breve termine
                b.cells = tuple(cells[k].tolist())
                b.focus = int(focus[k])
                b.last_x, b.last_h = X[k], H[k]             # per disegnare il cervello
                b.trace = T[k] if b.trace is None else b.trace + T[k]
                br = brains[k]
                if has[k]:
                    br.w3 += dW[k]
                    b.surprise += C.SURPRISE_SMOOTH * (float(surprise[k]) - b.surprise)
                b.pred, b.h_prev = pred_next[k], H[k]
                b.step(self, d)
                if learn_now:
                    if not b.dormant and b.alive:
                        # ricompensa = energia guadagnata rispetto al solito, più
                        # un premio per la sorpresa (CURIOSITÀ INTRINSECA)
                        r = ((b.energy - b.learn_energy) / C.LEARN_EVERY
                             + C.SURPRISE_REWARD * b.surprise)
                        adv = r - b.learn_base
                        br.learn(b.trace, adv)
                        b.remember(adv, b.trace)     # SONNO: tiene i momenti importanti
                        b.learn_base += 0.1 * (r - b.learn_base)
                    b.trace = None
                    b.learn_energy = b.energy
        self._neighbors_and_push()
        if self.tick % C.EYES_EVERY == 0:
            self._eyes()
        self._carnivores_and_corpses()
        self._carnivore_radio()
        self.protozoa.step()          # PREDATORI ESTERNI
        self.natura.step()            # BDELLOVIBRIO
        self._vegetarian_alarm()

        survivors = []
        population = len(self.bacteria)
        for b in self.bacteria:
            if not b.alive:
                self._on_death(b)
                population -= 1
            elif b.can_divide() and population < (C.MAX_BACTERIA if b.predator else
                                                  C.MAX_BACTERIA * C.VEG_POP_CAP):
                # (una parte dei posti resta ai carnivori)
                starving = self.food_at(b.x, b.y) < C.STARVATION_FOOD
                hard = b.predator and self.prey_at(b.x, b.y) < C.CANNIBAL_PREY_SCARCE
                daughters = b.divide(starving, hard)
                b.daughters = daughters
                if b.mate is not None:              # INCROCIO: una figlia nasce ibrida
                    self.colonies.hybrid(daughters[0], b.mate)
                if b.neighbors >= C.DISPERSAL_CROWD and b.crowd:
                    # DISPERSIONE: nate in mezzo alla folla, partono dalla parte opposta
                    mx = sum(o.x for o in b.crowd) / len(b.crowd)
                    my = sum(o.y for o in b.crowd) / len(b.crowd)
                    away = math.atan2(b.y - my, b.x - mx)
                    for d in daughters:
                        d.heading = away + random.uniform(-0.6, 0.6)
                b.log(self.tick, f"si divide: figlie #{daughters[0].id} e #{daughters[1].id}")
                self.sound_events["divisione"] += 1
                for d in daughters:
                    d.log(self.tick, f"nasce da #{b.id} (generazione {d.generation})")
                    if self.tree.check(d, self.tick):
                        d.log(self.tick, f"fonda una specie nuova: S{d.species}")
                self.predators_born += sum(1 for d in daughters if d.predator and not b.predator)
                survivors.extend(daughters)
                self.births += 2
                population += 1
            else:
                survivors.append(b)
        self.bacteria = survivors

        if self.tick % C.FOOD_UPDATE_EVERY == 0:
            self._regrow()
            if self.has_rivers:
                self.food[self.river_cells] = 0.0      # nel fiume il cibo è portato via
            self._constructions()
        if self.tick % C.IQ_EVERY == 0:
            self._measure_iq()
        if self.tick % C.COLONY_EVERY == 0:
            self.colonies.update()
            self.natura.observe()
        self._age_corpses()
        self._events()
        if self.tick % C.HISTORY_EVERY == 0:
            st = self.stats()
            row = {"tick": self.tick}
            for k in ("vegetariani", "carnivori", "cannibali", "specie_vive", "cibo", "letargo",
                      "spore", "biofilm", "infetti", "vedette", "aggiratori", "neuroni_medi",
                      "colonie_vive", "protozoi", "cacciatori", "nuotatori", "annegati",
                      "ibridi", "attraversamenti", "mangiati_protozoi", "persistenti", "filamenti",
                      "sciamatori", "fotosintetici", "aerobi", "con_crispr", "ossigeno", "luce",
                      "bdellovibrio", "lisogeni", "diversita", "gram_pos", "capsulati", "fase_stazionaria"):
                row[k] = st.get(k, 0)
            row["qi"] = self.iq if self.iq is not None else 100.0
            for g in C.GENES:
                if g != "hue":
                    row["gene_" + g] = st.get(g, 0.0)
            if self.regions:
                row.update(self.region_counts())
            self.history_full.append(row)
            self.history.append((len(self.bacteria), float(self.food.sum()) * FOOD_AREA,
                                 sum(1 for b in self.bacteria if b.predator)))

    def _on_death(self, b):
        self.deaths[b.cause] = self.deaths.get(b.cause, 0) + 1
        self.bio.on_death(b)                 # SEGNALI DI MORTE
        b.log(self.tick, f"muore: {b.cause}")
        self.sound_events["morte"] += 1
        if b.cause == "predato" and b.predator:
            self.cannibalized += 1
        if b.cause in ("predato", "protozoo", "ospite"):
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
        # RICICLO: anche azoto e ferro tornano al terreno
        ei, ej = self.env.cell(b.x, b.y)
        self.natura.nitrogen[ei, ej] = min(1.0, self.natura.nitrogen[ei, ej] + C.CORPSE_N)
        self.bio.iron[ei, ej] = min(1.0, self.bio.iron[ei, ej] + C.CORPSE_IRON)
        ci, cj = self._cell(b.x, b.y)
        i0, i1 = max(ci - 1, 0), min(ci + 2, self.gw)
        j0, j1 = max(cj - 1, 0), min(cj + 2, self.gh)
        n = (i1 - i0) * (j1 - j0)
        self.food[i0:i1, j0:j1] += nutrient / n / FOOD_AREA
        np.clip(self.food[i0:i1, j0:j1], 0, C.FOOD_MAX, out=self.food[i0:i1, j0:j1])

    # --- utilità ------------------------------------------------------------
    def spawn(self, x, y):
        if len(self.bacteria) < C.MAX_BACTERIA:
            b = Bacterium(x, y)
            self.tree.check(b, self.tick)     # un ceppo nuovo è una specie nuova
            self.bacteria.append(b)

    def bacterium_at(self, x, y, tolerance=12.0):
        best, best_d = None, tolerance ** 2
        for b in self.bacteria:
            d = (b.x - x) ** 2 + (b.y - y) ** 2
            if d < max(best_d, b.radius ** 2):
                best, best_d = b, d
        return best

    # --- ALLEVAMENTO (selezione artificiale con il mouse) ---------------------------
    def reward(self, b):
        """Premio: tanta energia e taglia da divisione, così fa figli presto."""
        b.energy = min(b.max_energy, b.energy + C.BREED_REWARD * b.max_energy)
        b.radius = max(b.radius, b.genome["division_size"])
        b.cooldown = 0
        b.favored += 1
        b.log(self.tick, "premiato dall'allevatore")

    def punish(self, b):
        b.energy *= 1.0 - C.BREED_PUNISH
        b.favored -= 1
        b.log(self.tick, "punito dall'allevatore")

    def voice_meaning(self, predator=False):
        """LINGUAGGIO: cosa "vuol dire" la voce? Correlazione tra la voce e
        il pericolo / il cibo che il parlante sente. Restituisce (pericolo, cibo)."""
        v, d, f = [], [], []
        for b in self.bacteria:
            if b.predator == predator and b.last_x is not None and not b.dormant:
                v.append(b.voice)
                d.append(b.last_x[7])
                f.append(b.last_x[0])
        if len(v) < 20 or np.std(v) < 1e-6:
            return 0.0, 0.0
        v = np.array(v)

        def corr(x):
            x = np.array(x)
            return 0.0 if np.std(x) < 1e-9 else float(np.corrcoef(v, x)[0, 1])
        return corr(d), corr(f)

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
             "assetati": sum(1 for b in self.bacteria if b.water < C.WATER_SEEK),
             "letargo": sum(1 for b in self.bacteria if b.dormant and not b.spore),
             "morti_sete": self.deaths.get("sete", 0),
             "morti_tossine": self.deaths.get("tossine", 0),
             "morti_rifiuti": self.deaths.get("rifiuti", 0),
             "morti_fagi": self.deaths.get("fago", 0),
             "biofilm": sum(1 for b in self.bacteria if b.biofilm),
             "quorum": sum(1 for b in self.bacteria if b.quorum),
             "spore": sum(1 for b in self.bacteria if b.spore),
             "infetti": sum(1 for b in self.bacteria if b.infected),
             "geni_scambiati": self.env.hgt,
             "esploratori": sum(1 for b in self.bacteria if b.explore),
             "vedette": sum(1 for b in self.bacteria if b.is_sentinel),
             "aggiratori": sum(1 for b in self.bacteria if b.is_flanker),
             "falsi_allarmi": self.false_alarms,
             "imitazioni": self.imitations,
             "dono_parenti": self.kin_shared,
             "lotte": self.fights,
             "cessioni": self.yields,
             "falchi": sum(1 for b in self.bacteria if b.is_hawk),
             "smascherati": self.unmasked,
             "finti_morti": sum(1 for b in self.bacteria if b.feign),
             "appostati": sum(1 for b in self.bacteria if b.lurking),
             "catture_agguato": self.traps,
             "trappole": sum(1 for b in self.bacteria if b.is_trapper),
             "con_piano": sum(1 for b in self.bacteria if b.plan is not None),
             "parlanti": sum(1 for b in self.bacteria if b.voice),
             "sorpresa_media": (sum(b.surprise for b in self.bacteria)
                                / max(1, len(self.bacteria))),
             "qi": self.iq,
             "scambi": self.trades,
             "lezioni": self.teachings,
             "muri_costruiti": len(self.built),
             "orti": len(self.farms),
             "giocano": sum(1 for b in self.bacteria if b.playing),
             "difensori": sum(1 for b in self.bacteria if b.role == "difensore"),
             "raccoglitori": sum(1 for b in self.bacteria if b.role == "raccoglitore"),
             "riproduttori": sum(1 for b in self.bacteria if b.role == "riproduttore"),
             "cultura": (sum(float(np.abs(b.genome.brain.learned()).mean()) for b in self.bacteria)
                         / max(1, len(self.bacteria))),
             "con_mappa": sum(1 for b in self.bacteria if b.food_mem is not None),
             "neuroni_medi": (sum(int(b.genome.brain.active.sum()) for b in self.bacteria)
                              / max(1, len(self.bacteria))),
             "connessioni_medie": (sum(b.genome.brain.size for b in self.bacteria)
                                   / max(1, len(self.bacteria))),
             "specie_vive": len(self.tree.alive_species()),
             "specie_totali": len(self.tree.species),
             "carnivori_mangiati": self.cannibalized,
             "cadaveri": len(self.corpses),
             "cadaveri_mangiati": self.corpses_eaten,
             "vegetariani": sum(1 for b in self.bacteria if not b.predator),
             "a_riposo": sum(1 for b in self.bacteria if b.resting),
             "carnivori_nati": self.predators_born,
             "cibo": float(self.food.sum()) * FOOD_AREA,
             "colonie_vive": len(self.colonies.alive_list()),
             "colonie_totali": len(self.colonies.list),
             "ibridi": self.colonies.hybrids,
             "incroci": self.colonies.conjugations,
             "alleanze": sum(1 for r in self.colonies.rel.values() if r == 1),
             "guerre": sum(1 for r in self.colonies.rel.values() if r == 2),
             "morti_batteriocine": self.deaths.get("batteriocine", 0),
             "annegati": self.deaths.get("annegato", 0),
             "persistenti": sum(1 for b in self.bacteria if b.persister),
             "filamenti": sum(1 for b in self.bacteria if b.filament),
             "sciamatori": sum(1 for b in self.bacteria if b.swarmer),
             "fotosintetici": sum(1 for b in self.bacteria if b.genome["photo"] > 0.5),
             "aerobi": sum(1 for b in self.bacteria if b.genome["aerobic"] > 0.5),
             "con_crispr": sum(1 for b in self.bacteria if b.crispr),
             "shock_termico": sum(1 for b in self.bacteria if b.heat_shock),
             "riserva_media": sum(b.reserve for b in self.bacteria) / max(1, len(self.bacteria)),
             "ossigeno": float(self.bio.oxygen.mean()),
             "acetato": float(self.bio.acetate.sum()),
             "luce": self.bio.light,
             "stagione": self.bio.season_name(),
             "trasduzioni": self.env.transductions,
             "non_vitali": self.deaths.get("non vitale", 0),
             "protozoi": len(self.protozoa.list),
             "protozoi_arrivati": self.protozoa.arrived,
             "mangiati_protozoi": self.protozoa.bacteria_eaten,
             "protozoi_uccisi": self.protozoa.killed_by_hunters,
             "cacciatori": sum(1 for b in self.bacteria
                               if not b.predator and b.genome["hunter"] >= C.HUNTER_MIN),
             "nuotatori": sum(1 for b in self.bacteria if b.swim_power() >= C.SWIM_SAFE),
             "attraversamenti": self.river_crossings,
             # NATURA
             "bdellovibrio": len(self.natura.bdellos),
             "bdelloplasti": sum(1 for b in self.bacteria if b.bdello),
             "lisogeni": sum(1 for b in self.bacteria if b.prophage),
             "gram_pos": sum(1 for b in self.bacteria if b.genome["gram"] >= C.GRAM_POSITIVE),
             "capsulati": sum(1 for b in self.bacteria if b.genome["capsule"] >= 0.5),
             "fase_stazionaria": sum(1 for b in self.bacteria if b.rpos),
             "diversita": getattr(self.natura, "shannon", 0.0),
             "azoto": float(self.natura.nitrogen.mean()),
             "in_acqua": sum(1 for b in self.bacteria if b.river_in is not None),
             "oasi_tipo": [sum(1 for o in self.oases if getattr(o, "kind", 0) == k)
                           for k in range(len(C.FOOD_KINDS))],
             "gusto": [sum(b.pref[k] for b in self.bacteria if not b.predator)
                       / max(1, sum(1 for b in self.bacteria if not b.predator))
                       for k in range(len(C.FOOD_KINDS))]}
        if n:
            s["gen_max"] = max(b.generation for b in self.bacteria)
            s["energia_media"] = sum(b.energy for b in self.bacteria) / n
            for name in C.GENES:
                if name != "hue":
                    s[name] = sum(b.genome[name] for b in self.bacteria) / n
        return s
