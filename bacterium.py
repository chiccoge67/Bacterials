"""Il singolo batterio: sensi, cervello, metabolismo, crescita, divisione, morte."""
import math
import random
from collections import deque

import config as C
import genome as genome_mod
from genome import Genome

_next_id = 0


def _new_id():
    global _next_id
    _next_id += 1
    return _next_id


class Bacterium:
    # --- AI avanzata: valori di partenza (anche per i salvataggi vecchi) ---
    eyes = (0.0,) * C.EYE_RAYS     # OCCHI: valore di ogni raggio
    eye_kind = (-1,) * C.EYE_RAYS  # OCCHI: tipo visto da ogni raggio (-1 = niente)
    voice = 0.0                    # LINGUAGGIO: la voce emessa
    heard = 0.0                    # voce media sentita
    heard_side = 0.0
    pred = None                    # PREVISIONE: sensi previsti per il tick dopo
    h_prev = None
    surprise = 0.1
    hunger = 0.0                   # ORMONI
    fear = 0.0
    satiety = 0.0
    episodes = ()                  # SONNO: ricordi importanti (ricompensa, traccia)
    trust = None                   # FIDUCIA: {chi ha dato l'allarme: fiducia}
    alarm_origin = None            # chi ha lanciato per primo l'allarme ricevuto
    alarm_check = None             # (origine, scadenza, confermato)
    yield_t = 0                    # FALCHI E COLOMBE: tick in cui cede il posto
    contest_t = -999
    feign = 0                      # FINTA MORTE: tick rimasti
    trap = None                    # TRAPPOLA: (x, y, tick) della pozza dove ha cacciato
    lurking = False                # appostato in attesa
    plan = None                    # PIANO DI VIAGGIO: (x, y) dell'oasi scelta
    plan_tick = -9999
    team = None                    # ARENA: squadra (campione) di appartenenza
    favored = 0                    # ALLEVAMENTO: premi (+) e punizioni (-) ricevuti
    cells = (0.0,) * C.MEM_CELLS   # CERVELLO RICORRENTE: celle di memoria
    focus = -1                     # ATTENZIONE: raggio su cui è concentrato
    role = None                    # SPECIALIZZAZIONE nel biofilm
    allies = None                  # SCAMBIO: alleati (id)
    playing = False                # GIOCO: giovane che si allena vicino a un adulto parente
    taste = (1.0, 1.0, 1.0)        # CIBI: quanto ha imparato che rende ogni tipo di cibo
    pref = (1.0, 1.0, 1.0)         # preferenza (taste normalizzato)
    colony = 0                     # COLONIE: a quale colonia appartiene
    mate = None                    # INCROCI: genoma ricevuto da un'altra colonia (plasmide)
    hybrid = False                 # nato da un incrocio tra colonie
    river_in = None                # FIUMI: dove è entrato in acqua
    drowning = 0.0                 # energia persa per tick nell'acqua
    crossed = 0                    # fiumi attraversati
    river_skill = 0.0              # abilità di nuoto imparata attraversando (passa alle figlie)

    def __init__(self, x, y, genome=None, energy=C.START_ENERGY,
                 radius=C.MIN_RADIUS, generation=0, heading=None):
        self.id = _new_id()
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.heading = random.uniform(0, 2 * math.pi) if heading is None else heading
        self.genome = genome or Genome()
        self.energy = energy
        self.radius = radius
        self.age = 0
        self.generation = generation
        self.cooldown = C.DIVISION_COOLDOWN // 2
        self.alive = True
        self.cause = None          # causa di morte: "fame" o "vecchiaia"
        self.neighbors = 0         # aggiornato dal mondo ad ogni tick
        self.last_turn = 0.0
        self.last_thrust = 0.0
        self.last_sprint = 0.0
        self.resting = False       # fermo: metabolismo ridotto e recupero
        self.children = 0
        self.digest = 0            # tick di digestione rimasti (predatori)
        self.kills = 0
        self.bumped = False        # ha urtato qualcuno in questo tick
        self.threat = None         # carnivoro visto (vegetariani)
        self.alarm = 0.0           # forza dell'allarme ricevuto/dato (0..1)
        self.alarm_x = self.alarm_y = 0.0   # dove sta il pericolo
        self.alarm_from = None     # chi ha passato l'allarme
        self.alarm_hops = 0        # passaggi dell'allarme ricevuto
        self.water = 1.0           # riserva d'acqua (0..1): si beve nelle pozze
        self.drinking = False
        self.dormant = 0           # tick di letargo trascorsi (0 = sveglio)
        self.spore = False         # spora: immobile, quasi immortale, germina col cibo
        self.spore_age = 0
        self.env_stress = 0.0      # costo per temperatura/pH lontani dai preferiti
        self.quorum = False        # sente il quorum (tanti compagni intorno)
        self.settle = 0            # tick di quorum quasi fermo (-> biofilm)
        self.biofilm = False
        self.infected = 0          # tick prima di esplodere per un fago (0 = sano)
        self.hgt = 0               # geni ricevuti per contatto
        self.species = None        # specie (albero genealogico)
        # --- intelligenza ---
        self.mem = (0.0, 0.0)      # MEMORIA: due neuroni nascosti del tick prima
        self.food_prev = 0.0       # cibo sentito al tick prima (per il trend)
        self.food_mem = None       # MAPPA MENTALE: (x, y, tick, quanto cibo)
        self.water_mem = None      # MAPPA MENTALE: (x, y) dell'ultima pozza usata
        self.trace = None          # APPRENDIMENTO: traccia delle prove fatte
        self.learn_energy = energy
        self.learn_base = 0.0      # ricompensa media attesa
        self.explore = 0           # CURIOSITÀ: tick di esplorazione rimasti
        self.explore_dir = 0.0
        self.liar = 0              # INGANNO: tick di falso allarme in corso
        self.aim = None            # RUOLI: punto puntato da un aggiratore
        self.diary = deque(maxlen=C.DIARY_LEN)   # DIARIO della sua vita
        self.daughters = None      # le figlie, dopo la divisione
        self.last_x = self.last_h = None         # ultimi sensi e neuroni (per vederli)
        self.shared = None         # preda segnalata da un compagno (carnivori)
        self.informer = None
        self.hops = 0              # passaggi del richiamo ricevuto
        self.crowd = []            # vicini da evitare dopo un urto
        self.target = None         # preda più vicina vista (solo carnivori)
        self.target_d2 = 0.0
        self.shared = None         # preda segnalata da un compagno (solo carnivori)
        self.informer = None       # il compagno che l'ha segnalata
        self.pack = 0              # alleati carnivori vicini (branco)

    @property
    def lifespan(self):
        """Età massima effettiva: i carnivori vivono più a lungo."""
        k = C.CARNIVORE_LIFESPAN_FACTOR if self.genome.predator else 1.0
        return self.genome["max_age"] * k

    @property
    def cannibal(self):
        return self.genome.cannibal

    @property
    def predator(self):
        return self.genome.predator

    # --- proprietà derivate -------------------------------------------------
    @property
    def max_energy(self):
        return 20.0 + 3.0 * self.radius * self.radius

    def metabolism(self):
        g = self.genome
        speed2 = self.vx * self.vx + self.vy * self.vy
        k = C.CARNIVORE_METABOLISM if self.predator else 1.0
        rest = C.REST_METABOLISM if self.resting else 1.0
        return (k * (rest * C.BASE_METABOLISM * self.radius * self.radius
                     + C.MOVE_COST * speed2 * self.radius
                     + C.SENSE_COST * g["sense_radius"]
                     + C.SPEED_TRAIT_COST * g["max_speed"]
                     + C.EFFICIENCY_TRAIT_COST * g["efficiency"]
                     # geni "chimici" (tossine, resistenze), biofilm e ambiente
                     + C.TOXIN_COST * g["toxin"]
                     + C.RESISTANCE_COST * g["resistance"]
                     + C.PHAGE_RES_COST * g["phage_res"]
                     + (C.BIOFILM_COST if self.biofilm else 0.0)
                     + C.CAMO_COST * g["camo"]
                     + C.BRAIN_CONN_COST * g.brain.size   # un cervello grande costa
                     + C.VOICE_COST * abs(self.voice)     # parlare costa
                     + self.sense_cost()                  # SENSI evoluti
                     + (C.DEFENDER_COST if self.role == "difensore" else 0.0)
                     + self.env_stress)) * (C.PLAY_COST if self.playing else 1.0)

    # --- sensi --------------------------------------------------------------
    def _steer(self, dx, dy, strength, side_gain=1.0):
        """Sensi "cibo davanti/sinistra/destra" che puntano verso (dx, dy)."""
        rel = math.atan2(dy, dx) - self.heading
        rel = (rel + math.pi) % (2 * math.pi) - math.pi
        return (strength * max(0.0, math.cos(rel)),
                strength * max(0.0, -math.sin(rel)) * side_gain,
                strength * max(0.0, math.sin(rel)) * side_gain)

    def is_kin(self, other):
        """PARENTELA: stessa specie e colore (marcatore genetico) molto simile."""
        if (other.species != self.species or other.predator != self.predator
                or other.colony != self.colony):
            return False
        dh = abs(self.genome["hue"] - other.genome["hue"])
        return min(dh, 1.0 - dh) < C.KIN_HUE

    @property
    def is_sentinel(self):
        return not self.predator and self.genome["sentinel"] > 0.5

    @property
    def is_flanker(self):
        return self.predator and self.genome["flank"] > 0.5

    def digestion(self, kind):
        """Quanto digerisce di un tipo di cibo (0..1): gli zuccheri tutti,
        proteine e grassi secondo l'enzima."""
        if kind == 0:
            return 1.0
        g = self.genome["protease" if kind == 1 else "lipase"]
        return C.DIGEST_MIN + (1.0 - C.DIGEST_MIN) * g

    def learn_taste(self, kind, value):
        """RICERCA DEL CIBO MIGLIORE: aggiorna quanto rende quel tipo di cibo."""
        t = list(self.taste)
        t[kind] += C.TASTE_LEARN * (value - t[kind])
        self.taste = tuple(t)
        top = max(t)
        self.pref = tuple(max(C.TASTE_MIN, v / top) for v in t)

    def sense_cost(self):
        """EVOLUZIONE DEI SENSI: ogni senso costa in proporzione al gene,
        e sotto SENSE_MIN il senso non c'è e non costa niente."""
        g = self.genome
        cost = 0.0
        for name, k in (("eyesight", C.EYESIGHT_COST), ("hearing", C.HEARING_COST),
                        ("smell", C.SMELL_COST)):
            if g[name] >= C.SENSE_MIN:
                cost += k * g[name]
        cost += C.ENZYME_COST * (g["protease"] + g["lipase"])
        cost += C.SWIM_COST * g["swim"]              # FIUMI: flagelli da nuotatore
        cost += C.HUNTER_COST * g["hunter"]          # armi contro i protozoi
        if not self.predator:            # COLONIE: produrre batteriocine costa
            cost += C.BACTERIOCIN_COST * g["bacteriocin"]
        return cost

    def lead(self, t, own_speed):
        """MODELLO DEGLI ALTRI: dove sarà `t` quando lo raggiungo? Mira davanti
        a lui, tanto più quanto è alto il gene foresight."""
        dx, dy = t.x - self.x, t.y - self.y
        ticks = math.hypot(dx, dy) / max(own_speed, 0.1)
        k = min(C.FORESIGHT_TICKS, self.genome["foresight"] * C.FORESIGHT_MAX * ticks)
        return t.x + getattr(t, "vx", 0.0) * k, t.y + getattr(t, "vy", 0.0) * k

    @property
    def is_hawk(self):
        return not self.predator and self.genome["aggression"] > 0.5

    @property
    def is_trapper(self):
        return self.predator and self.genome["ambush"] > 0.5

    def fooled_by(self, prey):
        """FINTA MORTE: un predatore (non un saprofago) crede che la preda
        immobile sia morta (ogni predatore ci casca o no, sempre uguale)."""
        return (prey.feign and not self.scavenger
                and (self.id * 7919 + prey.id * 104729) % 1000 < C.FEIGN_FOOL * 1000)

    def sense(self, world):
        r = self.genome["sense_radius"]
        g = self.genome
        # per un predatore il "cibo" sono le prede
        if self.predator:
            smell = world.prey_at
        else:
            # i vegetariani "sentono" il cibo pesato da quanto lo gradiscono
            def smell(x, y, _w=world, _b=self):
                return _w.taste_at(_b, x, y)
        here = smell(self.x, self.y)
        # MEMORIA: il cibo è aumentato o diminuito rispetto al tick prima?
        trend = max(-1.0, min(1.0, (here - self.food_prev) * C.FOOD_TREND_SCALE))
        self.food_prev = here
        # MAPPA MENTALE: ricorda il posto più ricco dove è stato
        if not self.predator and here > C.MEMORY_FOOD_MIN:
            m = self.food_mem
            if m is None or here >= m[3] * 0.8 or world.tick - m[2] > C.MEMORY_FADE / 2:
                self.food_mem = (self.x, self.y, world.tick, here)

        def probe(angle, fn=smell, base=here):
            a = self.heading + angle
            return fn(self.x + math.cos(a) * r, self.y + math.sin(a) * r) - base

        # pericolo: per i vegetariani tutti i carnivori, per i carnivori normali
        # i cannibali; un cannibale non teme nessuno
        danger_fn = (world.danger_at if not self.predator else
                     world.cannibal_at if not self.cannibal else (lambda x, y: 0.0))
        danger = danger_fn(self.x, self.y)
        danger_side = (probe(math.pi / 4, danger_fn, 0) - probe(-math.pi / 4, danger_fn, 0))
        if not self.predator and self.alarm > 0.05 and not self.liar:
            # ALLARME: sa dove sta il carnivoro (visto o segnalato dai compagni)
            rel = math.atan2(self.alarm_y - self.y, self.alarm_x - self.x) - self.heading
            rel = (rel + math.pi) % (2 * math.pi) - math.pi
            side = math.sin(rel)
            if math.cos(rel) > 0 and abs(side) < 0.5:   # pericolo davanti: gira deciso
                side = 0.5 if side >= 0 else -0.5
            danger = max(danger, self.alarm)
            danger_side = side * self.alarm

        ahead, left, right = probe(0.0), probe(-math.pi / 4), probe(math.pi / 4)
        if here > C.MEMORY_FOOD_MIN and not self.predator:
            self.plan = None                               # arrivato: il viaggio è finito
        m = self.food_mem
        if m is not None and world.tick - m[2] > C.MEMORY_FADE:
            self.food_mem = m = None                       # ricordo svanito
        if here < 0.03 and abs(ahead) + abs(left) + abs(right) < 0.03:
            if m is not None and not self.predator:
                # MAPPA MENTALE: torna dove ricordava del cibo; se arrivato
                # non c'è più niente, cancella il ricordo
                dx, dy = m[0] - self.x, m[1] - self.y
                if dx * dx + dy * dy < C.MEMORY_REACH ** 2:
                    self.food_mem = None
                else:
                    ahead, left, right = self._steer(dx, dy, 0.4)
            if self.food_mem is None or self.predator:
                # PIANIFICARE IL VIAGGIO: nel deserto sceglie l'oasi migliore
                # (cibo, distanza, energia e acqua per arrivarci, pericoli) e la
                # rivede ogni PLAN_EVERY tick
                if self.plan is None or world.tick - self.plan_tick > C.PLAN_EVERY:
                    old = self.plan
                    self.plan = world.plan_trip(self)
                    self.plan_tick = world.tick
                    if self.plan is not None and self.plan != old:
                        self.log(world.tick, "pianifica il viaggio verso un'oasi")
                if self.plan is not None:
                    ahead, left, right = self._steer(self.plan[0] - self.x, self.plan[1] - self.y, 0.35)
                else:
                    # senza piano segue il "profumo" lontano delle oasi
                    sx, sy = world.smell_dir(self.x, self.y)
                    ahead, left, right = self._steer(sx, sy, 0.3)
        smell_k = 2.0 * g["smell"] if g["smell"] >= C.SENSE_MIN else 0.0   # OLFATTO evoluto
        if not self.predator and smell_k:
            # CHEMIOTASSI: i nutrienti si diffondono dalle oasi e creano un
            # gradiente; il batterio confronta la concentrazione davanti e ai
            # lati con quella dove si trova e risale verso il più concentrato
            env = world.env
            c0 = env.chemo_at(self.x, self.y)
            d = C.CHEMO_PROBE

            def grad(angle):
                a = self.heading + angle
                c = env.chemo_at(self.x + math.cos(a) * d, self.y + math.sin(a) * d)
                return max(0.0, min(1.0, (c - c0) / C.CHEMO_SCALE))
            ahead += C.CHEMO_WEIGHT * smell_k * grad(0.0)
            left += C.CHEMO_WEIGHT * smell_k * grad(-math.pi / 4)
            right += C.CHEMO_WEIGHT * smell_k * grad(math.pi / 4)
        if self.predator:
            # Un carnivoro punta la preda che vede lui; se non ne vede, quella
            # che gli ha segnalato un compagno via radio (COMM_RADIUS).
            t, scale = None, 1.0
            if self.target is not None and self.target.alive:
                t, scale = self.target, world.VIEW
            elif self.shared is not None and self.shared.alive:
                t, scale = self.shared, C.COMM_RADIUS * (self.hops + 1) + world.VIEW
            here = 0.0
            self.aim = None
            if t is not None:
                dx, dy = t.x - self.x, t.y - self.y
                if (self.is_flanker and not getattr(t, "corpse", False)
                        and dx * dx + dy * dy > C.FLANK_OFFSET ** 2):
                    # RUOLI: l'aggiratore mira dove la preda sta andando, un
                    # po' di lato, per tagliarle la strada; l'inseguitore la
                    # punta dritta
                    side = 1 if self.id % 2 else -1
                    sp = math.hypot(t.vx, t.vy) + 1e-6
                    ax = t.x + t.vx * C.FLANK_LEAD - t.vy / sp * C.FLANK_OFFSET * side
                    ay = t.y + t.vy * C.FLANK_LEAD + t.vx / sp * C.FLANK_OFFSET * side
                    self.aim = (ax, ay)
                    dx, dy = ax - self.x, ay - self.y
                elif not getattr(t, "corpse", False) and self.genome["foresight"] > 0.05:
                    # MODELLO DEGLI ALTRI: l'inseguitore mira dove la preda sta andando
                    sp = self.genome["max_speed"] * world.move_scale * C.CARNIVORE_SPEED_FACTOR
                    ax, ay = self.lead(t, sp)
                    dx, dy = ax - self.x, ay - self.y
                rel = math.atan2(dy, dx) - self.heading
                rel = (rel + math.pi) % (2 * math.pi) - math.pi
                near = max(0.0, 1.0 - math.hypot(dx, dy) / scale)
                ahead = near * max(0.0, math.cos(rel))
                left = near * max(0.0, -math.sin(rel)) * 2
                right = near * max(0.0, math.sin(rel)) * 2
                # "cibo qui" = preda a portata di bocca: finché è lontana il
                # vecchio istinto "qui non c'è cibo, nuota" lo fa scattare
                if t is self.target:
                    here = near ** 4
            self.lurking = False
            if (t is None and self.trap is not None and self.is_trapper
                    and world.tick - self.trap[2] < C.TRAP_FADE):
                # TRAPPOLA: torna alla pozza dove ha già cacciato e aspetta
                # fermo che le prede vengano a bere
                dx, dy = self.trap[0] - self.x, self.trap[1] - self.y
                if dx * dx + dy * dy < C.TRAP_WAIT ** 2:
                    self.lurking = True
                    here, ahead, left, right = 1.0, 0.0, 0.0, 0.0
                else:
                    ahead, left, right = self._steer(dx, dy, 0.4)

        exploring = False
        if self.explore and not (self.predator and self.target is not None):
            # CURIOSITÀ: esplora in una direzione nuova finché trova cibo
            if here > C.MEMORY_FOOD_MIN:
                self.explore = 0
            else:
                exploring = True
                ahead, left, right = self._steer(math.cos(self.explore_dir),
                                                 math.sin(self.explore_dir), 0.4)
        if (self.is_sentinel and not exploring and self.neighbors > C.SENTINEL_CROWD
                and self.crowd and self.alarm < 0.3):
            # VEDETTA: in mezzo al gruppo si sposta verso il bordo per fare la guardia
            cx = sum(b.x for b in self.crowd) / len(self.crowd)
            cy = sum(b.y for b in self.crowd) / len(self.crowd)
            ahead, left, right = self._steer(self.x - cx, self.y - cy, 0.4)
            here = min(here, 0.2)

        # SETE: con poca acqua il batterio va alla pozza più vicina e beve.
        # Un vegetariano ci va appena la riserva scende sotto WATER_SEEK; un
        # carnivoro preferisce finire la caccia, a meno che la sete sia urgente.
        thirsty = self.water < C.WATER_SEEK or (self.drinking and self.water < C.WATER_FULL)
        if self.predator and thirsty:
            busy = ((self.target is not None and self.target.alive) or
                    (self.shared is not None and self.shared.alive))
            thirsty = self.water < C.WATER_URGENT or not busy
        if thirsty:
            if self.drinking:
                # dentro la pozza: si ferma e beve
                here, ahead, left, right = 1.0, 0.0, 0.0, 0.0
            else:
                # MAPPA MENTALE: torna alla pozza che ricorda; se non ne
                # conosce, segue l'umidità verso la più vicina
                if self.water_mem is not None:
                    wx, wy = self.water_mem[0] - self.x, self.water_mem[1] - self.y
                else:
                    wx, wy = world.water_dir(self.x, self.y)
                here = 0.0
                ahead, left, right = self._steer(wx, wy, 0.5, 2.0)

        # ORMONI ED EMOZIONI: la paura sale col pericolo e si spegne piano;
        # la fame segue lentamente la mancanza di energia
        self.fear = max(self.fear * C.FEAR_DECAY, min(1.0, danger))
        self.hunger += C.HUNGER_RATE * ((1.0 - self.energy / self.max_energy) - self.hunger)

        return [
            here,
            ahead,
            left,
            right,
            min(self.energy / 100.0, 2.0),
            min(self.neighbors / 6.0, 2.0),
            self.radius / self.genome["division_size"],
            danger,
            danger_side,
            1.0,
            trend,
            self.mem[0],
            self.mem[1],
            *self.eyes,
            self.heard,
            self.heard_side,
            min(1.0, self.surprise * C.SURPRISE_SCALE),
            self.hunger,
            self.fear,
            self.satiety,
            *self.cells,
        ]

    # --- un passo di vita ---------------------------------------------------
    def step(self, world, decision):
        """decision = (rotazione, spinta, scatto) calcolata dal cervello."""
        g = self.genome
        self.age += 1
        if self.cooldown > 0:
            # il riproduttore del biofilm è pronto a dividersi prima
            self.cooldown -= C.BREEDER_COOLDOWN if self.role == "riproduttore" else 1
            self.cooldown = max(self.cooldown, 0)
        if self.digest > 0:
            self.digest -= 1

        if self.spore:
            # SPORA: non invecchia, non consuma; è trasportata a caso dal mezzo
            self.age -= 1
            self.x += random.gauss(0, C.SPORE_DRIFT)
            self.y += random.gauss(0, C.SPORE_DRIFT)
            self.vx = self.vy = 0.0
            self._walls()
            return
        if self.dormant:
            # LETARGO: immobile, non consuma; dopo DORMANCY_TICKS si ricarica
            self.vx = self.vy = 0.0
            self.resting = True
            self.last_turn = self.last_thrust = self.last_sprint = 0.0
            self.dormant += 1
            self.voice = 0.0
            if self.dormant % C.SLEEP_REPLAY_EVERY == 0:
                self.dream()          # SONNO: ripassa i ricordi importanti
            if self.dormant > C.DORMANCY_TICKS:
                self.dormant = 0
                self.energy = C.DORMANCY_WAKE_ENERGY * self.max_energy
                self.log(world.tick, "si risveglia dal letargo")
            elif (self.dormant >= C.DORMANCY_LOOK_MIN
                  and (self.dormant + self.id) % C.DORMANCY_LOOK_EVERY == 0):
                # CIBO VICINO: se lo vede (sotto di sé o entro la sua vista) si
                # riprende con un po' di energia e ci va
                spot = self.food_in_sight(world)
                if spot is not None:
                    self.dormant = 0
                    self.energy = max(self.energy, C.DORMANCY_FOOD_ENERGY * self.max_energy)
                    self.food_mem = (spot[0], spot[1], world.tick, spot[2])
                    self.heading = math.atan2(spot[1] - self.y, spot[0] - self.x)
                    self.log(world.tick, "vede del cibo vicino: esce dal letargo per mangiare")
            if self.age > self.lifespan:
                self.die("vecchiaia")
            return

        if self.feign:
            # FINTA MORTE: immobile e muto come un cadavere
            self.feign -= 1
            self.vx = self.vy = 0.0
            self.voice = 0.0
            self.resting = True
            self.last_turn = self.last_thrust = self.last_sprint = 0.0
            if self.energy < C.REST_RECOVERY_CAP * self.max_energy:
                self.energy += C.VEG_REST_GAIN * self.max_energy
            self.water -= C.WATER_LOSS * world.water_mult
            if self.feign == 0:
                self.log(world.tick, "smette di fingersi morto")
            if self.age > self.lifespan:
                self.die("vecchiaia")
            return
        if (not self.predator and self.threat is not None
                and self.threat_d2 < C.FEIGN_DIST ** 2
                and random.random() < C.FEIGN_CHANCE * g["thanatosis"]):
            self.feign = C.FEIGN_TICKS
            world.feigns += 1
            self.log(world.tick, f"si finge morto davanti al carnivoro #{self.threat.id}")
            return

        if self.liar:
            self.liar -= 1
        if self.yield_t:
            self.yield_t -= 1
        bored = self.surprise < C.BORED      # PREVISIONE: niente di nuovo -> noia
        if self.explore:
            self.explore -= 1
        elif (self.food_prev < 0.2 and self.energy > 0.5 * self.max_energy
              and random.random() < C.EXPLORE_CHANCE * (g["curiosity"] + (0.3 if bored else 0.0))):
            # CURIOSITÀ: parte a esplorare in una direzione a caso
            self.explore = C.EXPLORE_TICKS
            self.explore_dir = random.uniform(0, 2 * math.pi)
            self.log(world.tick, "parte a esplorare in una direzione nuova")

        # 1) PENSARE: il cervello decide rotazione e spinta
        turn, thrust, sprint, voice = decision
        # LINGUAGGIO: sotto una certa soglia la voce è silenzio
        self.voice = voice if abs(voice) > C.VOICE_MIN else 0.0
        # SAZIETÀ: dopo un buon pasto rallenta e digerisce
        thrust *= 1.0 - C.SATIETY_SLOW * self.satiety * (1.0 - self.fear)
        if self.yield_t:
            thrust = max(thrust, 0.6)     # COLOMBA (o falco sconfitto): se ne va
        if (not self.predator and self.energy < C.EXHAUSTED * self.max_energy
                and self.threat is None):
            # SFINITO: un vegetariano senza forze si ferma a recuperare;
            # fugge solo se vede lui stesso il carnivoro (non per un allarme
            # passato dai compagni)
            thrust, sprint = 0.0, 0.0
        self.last_turn, self.last_thrust, self.last_sprint = turn, thrust, sprint

        # 2) MUOVERSI (con un po' di moto browniano)
        self.heading += turn * C.MAX_TURN + random.gauss(0, 0.05)
        # lo scatto aumenta la velocità (e quindi il consumo, ∝ velocità²)
        speed = thrust * g["max_speed"] * (1 + C.SPRINT_BONUS * sprint) * world.move_scale
        if self.predator:
            speed *= C.CARNIVORE_SPEED_FACTOR
        if self.biofilm:
            speed *= C.BIOFILM_SPEED      # attaccato al biofilm si muove poco
        speed *= 1.0 + C.FEAR_BOOST * self.fear   # PAURA: adrenalina
        k = 1.0 - C.FRICTION
        self.vx = self.vx * C.FRICTION + math.cos(self.heading) * speed * k
        self.vy = self.vy * C.FRICTION + math.sin(self.heading) * speed * k
        self.x += self.vx
        self.y += self.vy
        self._walls()
        if world.has_walls and world.wall_at(self.x, self.y):
            # MURO: torna indietro e rimbalza
            self.x -= self.vx
            self.y -= self.vy
            self.vx = self.vy = 0.0
            self.heading += math.pi + random.uniform(-0.5, 0.5)
            if world.wall_at(self.x, self.y):
                world.unstick(self)

        # FIUMI: la corrente trascina, chi non sa nuotare si sfinisce
        if world.has_rivers:
            self._river(world)

        # 3) MANGIARE
        # (i predatori mangiano male i nutrienti: vivono soprattutto di prede,
        #  vedi World._predation)
        factor = C.CARNIVORE_PLANT_FACTOR if self.predator else 1.0
        if self.is_sentinel:
            factor *= C.SENTINEL_EAT          # la vedetta mangia meno: fa la guardia
        if self.role == "raccoglitore":
            factor *= C.FORAGER_EAT           # SPECIALIZZAZIONE: chi raccoglie mangia di più
        elif self.role == "riproduttore":
            factor *= C.BREEDER_EAT
        if self.yield_t:
            factor = 0.0                      # ha ceduto il posto: non mangia
        eaten = world.eat(self.x, self.y, C.EAT_RATE * self.radius * factor) if factor else 0.0
        gain = 0.0
        if eaten > 0:
            world.env.add_waste(self.x, self.y, eaten)    # mangiare produce rifiuti
            # TIPI DI CIBO: ogni tipo rende diversamente, secondo gli enzimi
            kind = world.kind_at(self.x, self.y)
            value = C.FOOD_KIND_ENERGY[kind] * self.digestion(kind)
            gain = eaten * C.FOOD_TO_ENERGY * g["efficiency"] * value
            self.learn_taste(kind, value)
        self.energy += gain
        if not self.predator:
            world.iq_food += gain             # per l'indice di intelligenza
        # SAZIETÀ: sale mangiando, cala piano
        self.satiety = min(1.0, self.satiety * C.SATIETY_DECAY
                           + C.SATIETY_GAIN * gain / self.max_energy)

        # 4) CONSUMARE energia (metabolismo)
        self.resting = (self.vx * self.vx + self.vy * self.vy) < C.REST_SPEED ** 2
        cap = C.REST_RECOVERY_CAP * self.max_energy
        if self.resting and self.energy < cap:
            # RIPOSO: da fermo recupera energia (fino a una piccola riserva)
            if self.predator:
                self.energy += C.REST_RECOVERY - self.metabolism()
            else:
                # il vegetariano fermo non consuma e si ricarica
                self.energy += C.VEG_REST_GAIN * self.max_energy
        else:
            self.energy -= self.metabolism()
        if (self.predator and self.digest > 0 and self.resting
                and self.age % C.SLEEP_REPLAY_EVERY == 0):
            self.dream()      # SONNO: il carnivoro che digerisce ripassa la caccia

        # 5) CRESCERE se c'è energia in eccesso
        if (self.energy > C.GROWTH_MIN_ENERGY and self.radius < g["division_size"]
                and self.energy > C.REST_RECOVERY_CAP * self.max_energy):
            self.radius += C.GROWTH_RATE
            self.energy -= C.GROWTH_RATE * C.GROWTH_ENERGY_COST
        self.energy = min(self.energy, self.max_energy)
        self.energy -= self.drowning

        # 6) BERE: l'acqua cala sempre; dentro una pozza si beve
        self.water -= C.WATER_LOSS * world.water_mult
        was = self.drinking
        self.drinking = world.in_pond(self.x, self.y) or self.river_in is not None
        if self.drinking and not was and self.water < 0.6:
            self.log(world.tick, "arriva a una pozza e beve")
        if self.drinking:
            if self.water_mem is None or self.water < 0.5:
                self.water_mem = world.nearest_pond(self.x, self.y)   # se la ricorda
            self.water = min(1.0, self.water + C.WATER_DRINK)
        if self.water <= 0:
            self.water = 0.0
            self.energy -= C.THIRST_DAMAGE    # disidratazione

        # 7) MORIRE
        if self.energy <= 0:
            if self.water <= 0:
                self.die("sete")
            elif self.drowning > 0:
                self.die("annegato")         # sfinito nell'acqua: annega
            elif not self.predator:
                # un vegetariano senza energia va in LETARGO invece di morire;
                # se intorno non c'è proprio cibo può diventare SPORA
                self.energy = 0.0
                self.dormant = 1
                if (world.env.chemo_at(self.x, self.y) < C.SPORE_FOOD
                        and random.random() < self.genome["sporulation"]):
                    self.spore = True
                    self.spore_age = 0
                    self.infected = 0
                    self.log(world.tick, "senza cibo né energia diventa spora")
                else:
                    self.log(world.tick, "senza energia, va in letargo")
            else:
                self.die("fame")
        elif self.age > self.lifespan:
            self.die("vecchiaia")

    def swim_power(self):
        """Nuoto effettivo: il gene più quello che ha imparato (o ereditato
        come cultura) attraversando i fiumi."""
        return min(1.0, self.genome["swim"] + C.RIVER_LEARN * self.river_skill)

    def _river(self, world):
        if world.river_at(self.x, self.y):
            sw = self.swim_power()
            fx, fy = world.flow_at(self.x, self.y)
            drift = C.RIVER_FLOW * (1.0 - sw) * world.move_scale
            self.x += fx * drift
            self.y += fy * drift
            self._walls()
            self.drowning = C.RIVER_COST * (1.0 - sw) ** 2
            if self.river_in is None:
                self.river_in = (self.x, self.y, fx, fy)
                self.log(world.tick, "entra nel fiume" + (" e nuota" if sw >= C.SWIM_SAFE else
                                                          ": la corrente lo trascina"))
        else:
            if self.river_in is not None:
                # uscito: se si è spostato di traverso alla corrente più di
                # mezzo fiume, ha attraversato
                ex, ey, fx, fy = self.river_in
                if abs((self.x - ex) * -fy + (self.y - ey) * fx) > C.RIVER_WIDTH * 0.7:
                    self.crossed += 1
                    self.river_skill = min(1.0, self.river_skill + C.RIVER_SKILL_GAIN)
                    world.river_crossings += 1
                    self.log(world.tick, "attraversa il fiume!")
                self.river_in = None
            self.drowning = 0.0

    def _walls(self):
        r = self.radius
        if self.x < r:
            self.x, self.vx = r, abs(self.vx)
            self.heading = math.pi - self.heading
        elif self.x > C.WORLD_W - r:
            self.x, self.vx = C.WORLD_W - r, -abs(self.vx)
            self.heading = math.pi - self.heading
        if self.y < r:
            self.y, self.vy = r, abs(self.vy)
            self.heading = -self.heading
        elif self.y > C.WORLD_H - r:
            self.y, self.vy = C.WORLD_H - r, -abs(self.vy)
            self.heading = -self.heading

    def log(self, tick, text):
        """Scrive una riga nel diario del batterio."""
        self.diary.append((tick, text))

    def food_in_sight(self, world):
        """Cibo vicino: guarda sotto di sé e in 8 direzioni fino alla sua vista.
        Restituisce (x, y, quanto) del posto con più cibo, o None."""
        best = None
        here = world.food_at(self.x, self.y)
        if here >= C.DORMANCY_FOOD_WAKE:
            best = (self.x, self.y, here)
        view = C.SENTINEL_VIEW if self.is_sentinel else C.VEG_VIEW
        for k in range(8):
            a = k * math.pi / 4
            for d in (view / 2, view):
                x, y = self.x + math.cos(a) * d, self.y + math.sin(a) * d
                f = world.food_at(x, y)
                if f >= C.DORMANCY_FOOD_WAKE and (best is None or f > best[2]):
                    best = (x, y, f)
        return best

    def dream(self):
        """SONNO CHE CONSOLIDA: rivive un ricordo importante e ne rafforza la
        lezione (premiata se era andata bene, punita se era andata male)."""
        if self.episodes:
            adv, trace = random.choice(self.episodes)
            self.genome.brain.learn(trace, adv * C.SLEEP_GAIN)

    def remember(self, adv, trace):
        """Tiene i ricordi con la ricompensa (o la punizione) più forte."""
        if abs(adv) < C.EPISODE_MIN:
            return
        eps = list(self.episodes)
        if len(eps) >= C.EPISODES:
            k = min(range(len(eps)), key=lambda i: abs(eps[i][0]))
            if abs(eps[k][0]) >= abs(adv):
                return
            eps.pop(k)
        eps.append((adv, trace.copy()))
        self.episodes = eps

    def wake_up(self):
        """Fine del letargo o germinazione della spora."""
        self.spore = False
        self.dormant = 0
        self.energy = C.DORMANCY_WAKE_ENERGY * self.max_energy

    def die(self, cause):
        self.alive = False
        self.cause = cause

    # --- CACCIARE ------------------------------------------------------------
    @property
    def hunt_skill(self):
        """Resa sulle prede vive: 1 per un predatore puro (dieta 0)."""
        return C.DIET_MIN_SKILL + (1 - C.DIET_MIN_SKILL) * (1 - self.genome["diet"]) ** C.DIET_EXPONENT

    @property
    def scavenge_skill(self):
        """Resa sui cadaveri: 1 per un saprofago puro (dieta 1)."""
        return C.DIET_MIN_SKILL + (1 - C.DIET_MIN_SKILL) * self.genome["diet"] ** C.DIET_EXPONENT

    @property
    def scavenger(self):
        return self.predator and self.genome["diet"] >= C.DIET_SPLIT

    def can_eat(self, prey):
        # in branco si possono catturare prede più grandi
        ratio = C.PREY_SIZE_RATIO + C.PACK_SIZE_BONUS * self.pack
        # i cannibali possono mangiare anche altri carnivori
        return (self.predator and self.alive and prey.alive and prey is not self
                and (C.SPORE_EDIBLE or not prey.spore)   # anche in letargo profondo (spora) si mangia
                and not (prey.predator and self.is_kin(prey))   # i parenti non si mangiano
                and not self.fooled_by(prey)             # crede che sia morto
                and (not prey.predator or self.cannibal)
                and not getattr(prey, "corpse", False)
                and self.digest == 0
                and prey.radius <= self.radius * ratio)

    def scavenge(self, corpse):
        """Mangia un pezzo di cadavere (ogni tick finché lo tocca)."""
        bite = min(corpse.energy, C.SCAVENGE_RATE * self.radius)
        corpse.energy -= bite
        self.feed(bite * self.scavenge_skill)

    def devour(self, prey):
        """Inghiotte la preda. Restituisce l'energia ottenuta (una parte verrà
        divisa con i compagni dal mondo). I predatori specializzati rendono di più."""
        gain = ((max(prey.energy, 0) + C.PREY_BIOMASS * prey.radius ** 2)
                * C.PREDATION_EFFICIENCY * self.hunt_skill)
        self.digest = C.CARNIVORE_DIGEST
        self.kills += 1
        prey.die("predato")
        return gain

    def feed(self, energy):
        self.energy = min(self.energy + energy, self.max_energy)
        self.satiety = min(1.0, self.satiety + C.SATIETY_GAIN * energy / self.max_energy)

    # --- MOLTIPLICARSI ------------------------------------------------------
    def can_divide(self):
        return (self.alive
                and not self.infected and not self.dormant
                and self.cooldown == 0
                and self.radius >= self.genome["division_size"]
                and self.energy >= C.DIVISION_MIN_ENERGY)

    def divide(self, starving=False, hard_times=False):
        """Scissione binaria: due figlie con metà energia e metà area ciascuna.
        Ogni figlia riceve una copia del genoma che può mutare (di più se c'è
        carestia: starving=True)."""
        energy = (self.energy - C.DIVISION_COST) / 2.0
        radius = max(C.MIN_RADIUS, self.radius / math.sqrt(2))
        ox, oy = math.cos(self.heading) * radius, math.sin(self.heading) * radius
        daughters = []
        for sign in (1, -1):
            d = Bacterium(self.x + sign * ox, self.y + sign * oy,
                          genome=self.genome.mutated(starving, hard_times), energy=energy,
                          radius=radius, generation=self.generation + 1,
                          heading=self.heading + (0 if sign > 0 else math.pi))
            d.cooldown = C.DIVISION_COOLDOWN
            d.water = self.water
            d.species = self.species
            d.food_mem = None if d.predator else self.food_mem   # la mappa mentale passa alle figlie
            d.water_mem = self.water_mem
            d.trust = dict(self.trust) if self.trust else None   # la reputazione degli altri passa alle figlie
            d.trap = self.trap
            d.team = self.team
            d.cells = self.cells                  # la memoria lunga passa alle figlie
            d.taste, d.pref = self.taste, self.pref   # i gusti imparati passano alle figlie
            d.colony = self.colony
            d.river_skill = self.river_skill * C.CULTURE_KEEP   # chi sa nuotare lo insegna alle figlie
            daughters.append(d)
        self.alive = False
        self.cause = "divisione"
        return daughters
