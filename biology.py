"""BIOLOGIA REALE: tante piccole regole prese da quello che fanno davvero i
batteri. Ogni regola è nella lista MIGLIORIE (numerata, divisa per gruppi),
che il manuale e la dashboard mostrano così com'è.

Come funziona:
  - i CAMPI a grana grossa (ossigeno, acetato, ferro, siderofori, segnali di
    morte) e il tempo (giorno/notte, stagioni) si aggiornano ogni
    ENV_UPDATE_EVERY tick in `Biology.update`;
  - per ogni batterio, sempre ogni ENV_UPDATE_EVERY tick, `Biology.cell`
    calcola dei FATTORI (b.bio_eat, b.bio_metab, b.bio_speed, ...) che il
    batterio usa a ogni tick: così il costo per tick resta piccolo.
"""
import math
import random

import numpy as np

import config as C


MIGLIORIE = [
    # (gruppo, titolo, descrizione)
    ("Ciclo cellulare", "Fase di latenza", "Le figlie appena nate crescono più piano per un po' (devono preparare gli enzimi)."),
    ("Ciclo cellulare", "Divisione asimmetrica", "Le due figlie non ricevono esattamente la stessa energia."),
    ("Ciclo cellulare", "Polo vecchio", "La figlia che eredita il polo vecchio della cellula vive un po' meno (invecchiamento come in E. coli)."),
    ("Ciclo cellulare", "Senescenza", "Nell'ultimo 20% della vita il metabolismo cresce."),
    ("Ciclo cellulare", "Filamentazione (risposta SOS)", "Sotto un forte danno la cellula si allunga e smette di dividersi."),
    ("Ciclo cellulare", "Niente divisione senz'acqua", "Con poca acqua la divisione si blocca."),
    ("Ciclo cellulare", "Inibizione da contatto", "Se è circondata da troppi vicini non c'è spazio per dividersi."),
    ("Ciclo cellulare", "Costo della copia del DNA", "Ogni gene \"costoso\" alto rende la divisione più cara."),
    ("Ciclo cellulare", "Cellule persistenti", "Una piccola parte delle figlie nasce addormentata: resiste a tossine e antibiotici e si sveglia dopo."),
    ("Ciclo cellulare", "Memoria epigenetica", "Le figlie ereditano parte della paura e della fame della madre."),
    ("Ciclo cellulare", "Perdita dei plasmidi", "Senza nemici intorno il gene delle batteriocine, che costa, si perde piano."),
    ("Ciclo cellulare", "Legge di crescita", "Con cibo ricco ci si divide più grandi (le cellule ben nutrite sono più grosse)."),
    ("Ciclo cellulare", "Tempo di generazione e temperatura", "Al caldo ci si divide più spesso, al freddo meno."),
    ("Metabolismo", "Cinetica di Monod", "Quanto si mangia dipende dalla concentrazione del cibo e si satura."),
    ("Metabolismo", "Diauxia", "Cambiando tipo di cibo si digerisce peggio finché non si cambiano gli enzimi."),
    ("Metabolismo", "Repressione da catabolita", "Mangiando zuccheri gli enzimi per proteine e grassi vengono spenti e costano meno."),
    ("Metabolismo", "Riserve di glicogeno", "Il surplus di energia va in riserva e si usa quando si ha fame."),
    ("Metabolismo", "Respirazione", "Chi respira ossigeno (gene aerobico) ricava più energia dove c'è ossigeno."),
    ("Metabolismo", "Fermentazione", "Senza ossigeno si fermenta: si vive, ma si ricava meno energia."),
    ("Metabolismo", "Acetato", "Chi fermenta produce acetato, che resta nell'ambiente."),
    ("Metabolismo", "Cross-feeding", "Chi respira mangia l'acetato prodotto dai fermentatori: una colonia nutre l'altra."),
    ("Metabolismo", "Acidificazione", "L'acetato abbassa il pH della zona."),
    ("Metabolismo", "Metabolismo di trabocco", "Con cibo abbondantissimo anche chi respira produce un po' di acetato."),
    ("Metabolismo", "Fotosintesi", "Il gene fotosintesi dà energia dalla luce del giorno (come i cianobatteri)."),
    ("Metabolismo", "Q10", "Metabolismo e crescita raddoppiano a ogni \"10 gradi\" in più."),
    ("Metabolismo", "Risposta stringente", "Con tanta fame e poco cibo il metabolismo rallenta per risparmiare."),
    ("Metabolismo", "Autofagia", "Un batterio affamato si rimpicciolisce e ricava energia dal proprio corpo."),
    ("Metabolismo", "Modalità risparmio", "Con l'energia quasi finita si consuma solo il minimo."),
    ("Metabolismo", "Ferro limitante", "Il ferro disponibile limita la crescita."),
    ("Metabolismo", "Siderofori", "Chi produce siderofori cattura più ferro, per sé e per i vicini."),
    ("Metabolismo", "Beni pubblici e imbroglioni", "I siderofori servono a tutti nella zona: chi non li produce risparmia e approfitta."),
    ("Metabolismo", "Esoenzimi condivisi", "Proteasi e lipasi dei vicini aiutano a digerire (enzimi rilasciati fuori dalla cellula)."),
    ("Metabolismo", "Enzimi e temperatura", "Lontano dalla temperatura preferita gli enzimi rendono meno."),
    ("Ossigeno, luce e stagioni", "Campo di ossigeno", "L'ossigeno entra dall'aria, si diffonde ed è consumato da chi respira."),
    ("Ossigeno, luce e stagioni", "Zone senza ossigeno", "Dove ci sono tanti batteri che respirano l'ossigeno finisce."),
    ("Ossigeno, luce e stagioni", "Fiumi ossigenati", "L'acqua corrente porta ossigeno."),
    ("Ossigeno, luce e stagioni", "Ossigeno dai fotosintetici", "I batteri fotosintetici producono ossigeno di giorno."),
    ("Ossigeno, luce e stagioni", "Anaerobi stretti", "Chi non sa usare l'ossigeno ne viene danneggiato."),
    ("Ossigeno, luce e stagioni", "Giorno e notte", "La luce va e viene in un ciclo di giorno e notte."),
    ("Ossigeno, luce e stagioni", "Notte sullo schermo", "Di notte la vista si scurisce."),
    ("Ossigeno, luce e stagioni", "Stagioni", "La temperatura cambia con le stagioni."),
    ("Ossigeno, luce e stagioni", "Cibo stagionale", "D'estate il cibo ricresce di più, d'inverno di meno."),
    ("Ossigeno, luce e stagioni", "Pozze stagionali", "Le pozze si allargano d'inverno e si restringono d'estate."),
    ("Ossigeno, luce e stagioni", "Rugiada", "All'alba tutti ricevono un po' d'acqua."),
    ("Ossigeno, luce e stagioni", "Raggi UV", "A mezzogiorno gli UV danneggiano chi non ha pigmenti."),
    ("Ossigeno, luce e stagioni", "Mutazioni da UV", "Le figlie nate sotto il sole di mezzogiorno mutano di più."),
    ("Ossigeno, luce e stagioni", "Pigmenti", "Il gene pigmento protegge dagli UV (e costa)."),
    ("Ossigeno, luce e stagioni", "Acqua fresca", "I fiumi sono più freschi del terreno intorno."),
    ("Movimento", "Corsa e capriola", "Quando il cibo cala la direzione cambia più spesso (passeggiata casuale guidata)."),
    ("Movimento", "Sciame", "Con quorum e tanto cibo i batteri diventano sciamatori, più veloci."),
    ("Movimento", "Magnetotassi", "Il gene magnetosomi è una bussola: meno deviazioni casuali nei viaggi."),
    ("Movimento", "Aerotassi", "Chi respira gira verso l'ossigeno, chi fermenta se ne allontana."),
    ("Movimento", "Termotassi", "Si gira verso la temperatura preferita."),
    ("Movimento", "Chemorepulsione", "Si gira lontano dalle batteriocine delle colonie nemiche."),
    ("Movimento", "Moto browniano", "I batteri piccoli sono sballottati di più."),
    ("Movimento", "Matrice del biofilm", "Nel biofilm di un'altra colonia si nuota più piano."),
    ("Movimento", "Freddo", "Al freddo si nuota più piano."),
    ("Movimento", "Fatica", "Lo scatto prolungato stanca: si scatta di meno finché non si recupera."),
    ("Movimento", "Dispersione", "Le figlie nate in mezzo alla folla partono nella direzione opposta."),
    ("Movimento", "Corrente sulle spore", "I fiumi trascinano anche le spore."),
    ("Movimento", "Colonizzare oltre il fiume", "Un buon nuotatore in forze che vede un fiume vicino parte dritto per attraversarlo."),
    ("Movimento", "Nuotare di traverso", "In acqua il nuotatore punta dritto all'altra riva, di traverso alla corrente, e non si ferma a metà."),
    ("Movimento", "Fatica del nuoto", "Più si nuota bene, meno l'acqua stanca: oltre una soglia di nuoto non si fatica più."),
    ("Segnali", "Segnali di morte", "I batteri morti liberano un odore di pericolo; i vegetariani evitano quelle zone."),
    ("Segnali", "Allarme chimico", "Chi sente molto odore di morte si mette in allarme."),
    ("Genetica", "Ceppi mutatori", "Il gene mutatore fa nascere figli più diversi (utile quando l'ambiente cambia)."),
    ("Genetica", "Mutazioni da stress", "Le figlie di madri danneggiate mutano di più."),
    ("Genetica", "Mutazioni letali", "Con tante mutazioni una figlia può non essere vitale."),
    ("Genetica", "Barriera tra colonie", "I geni passano meno tra colonie diverse."),
    ("Genetica", "Memoria CRISPR", "Chi sopravvive a un fago se lo ricorda: si infetta molto meno, e anche le figlie."),
    ("Genetica", "Trasduzione", "I fagi portano geni dall'ospite morto ai nuovi infetti."),
    ("Genetica", "Incompatibilità degli ibridi", "Gli ibridi tra genitori molto diversi hanno un metabolismo meno efficiente."),
    ("Stress", "Shock termico", "Lontano dalla temperatura preferita si producono proteine dello shock: costano, ma proteggono."),
    ("Stress", "Spore per la siccità", "Senz'acqua si diventa spora più facilmente."),
    ("Stress", "Spore per la fame", "Con tanta fame si diventa spora più facilmente."),
    ("Stress", "Freddo intenso", "Al gelo tutto rallenta, metabolismo compreso."),
    ("Stress", "Persistenti protette", "Le persistenti non sentono tossine né batteriocine."),
    ("Stress", "Pozze gelate", "In pieno inverno le pozze gelano e si beve molto meno."),
    ("Vita di gruppo", "Effetto Allee", "Le colonie piccolissime crescono più piano."),
    ("Vita di gruppo", "Canali d'acqua nel biofilm", "Nel biofilm l'acqua si perde la metà."),
    ("Vita di gruppo", "Biofilm più fitto, più forte", "Più vicini ci sono nel biofilm, più protegge."),
    ("Vita di gruppo", "Suicidio altruista", "Chi produce tante batteriocine, morendo, le libera tutte contro i rivali (come le colicine)."),
    ("Vita di gruppo", "Orologio circadiano", "Di notte i fotosintetici riposano."),
    ("Protozoi", "Pascolo selettivo", "I protozoi preferiscono le prede piccole."),
    ("Protozoi", "Filamenti indigeribili", "Un batterio allungato in filamento è troppo grande da inghiottire."),
    ("Protozoi", "Microcolonie", "In gruppo fitto il morso del protozoo fallisce più spesso."),
    ("Protozoi", "Cisti", "Un protozoo affamato si chiude in una cisti e si riapre quando sente prede."),
    ("Protozoi", "Anello microbico", "I protozoi restituiscono nutrienti a ogni boccone."),
    ("Protozoi", "Sazietà dei protozoi", "Un protozoo sazio rallenta."),
    ("Protozoi", "Fiuto dei cacciatori", "I cacciatori sentono l'odore dei protozoi da lontano e vanno a cercarli."),
    ("Protozoi", "Inseguimento", "Il cacciatore che vede un protozoo lo insegue a tutta forza."),
    ("Protozoi", "Arrivi sparsi", "I protozoi arrivano vicino a colonie diverse, non tutti nello stesso posto."),
    ("Eventi", "Pioggia", "Tutti bevono e le pozze si allargano."),
    ("Eventi", "Ondata di calore", "La temperatura sale per un po'."),
    ("Eventi", "Fioritura", "Alcune oasi si riempiono di colpo."),
    ("Eventi", "Metalli pesanti", "Una zona fertile viene inquinata da metalli tossici."),
    ("Eventi", "Glaciazione con le stagioni", "La glaciazione ora si somma alle stagioni (prima le stagioni l'avrebbero cancellata)."),
    ("Genetica", "Trasposoni", "Raramente un gene salta e si spegne in una figlia."),
    ("Genetica", "Duplicazione genica", "Raramente un gene si duplica e diventa più forte."),
    ("Osservazione", "Orologio e stagione", "In alto a destra: giorno, ora e stagione."),
    ("Osservazione", "Mappa dell'ossigeno", "Tasto T: dove c'è ossigeno."),
    ("Osservazione", "Mappa dell'acetato", "Tasto T: dove si accumula l'acetato."),
    ("Osservazione", "Mappa del ferro", "Tasto T: dove c'è ferro."),
    ("Osservazione", "Mappa dei segnali di morte", "Tasto T: dove sono morti tanti batteri."),
    ("Osservazione", "Filamenti visibili", "Le cellule in risposta SOS sono disegnate allungate."),
    ("Osservazione", "Persistenti visibili", "Le cellule persistenti sono più scure."),
    ("Osservazione", "Sciamatori visibili", "Gli sciamatori hanno il bordo chiaro."),
    ("Osservazione", "Stato del selezionato", "Il pannello mostra persistente, filamento, sciame, CRISPR, respirazione, riserve..."),
    ("Osservazione", "Scheda Biologia", "La dashboard elenca tutte queste regole e i loro numeri in diretta."),
    ("Osservazione", "Ibridi nell'albero", "Nell'albero delle specie le specie ibride sono segnate con ×."),
    ("Osservazione", "Colonie sulla minimappa", "I vegetariani sulla minimappa hanno il colore della loro colonia."),
]


class Biology:
    def __init__(self, world):
        self.world = world
        env = world.env
        self.ew, self.eh = env.ew, env.eh
        shape = (self.ew, self.eh)
        self.oxygen = np.full(shape, 0.8)
        self.acetate = np.zeros(shape)
        self.iron = np.clip(env._landscape() * 0.6 + C.IRON_BASE * 0.7, 0.05, 1.0)
        self.siderophore = np.zeros(shape)
        self.necromone = np.zeros(shape)
        self.exo = np.zeros((2,) + shape)      # esoenzimi nella cella (proteasi, lipasi)
        self.light = 1.0
        self.season = 0.0                      # -1 inverno ... +1 estate
        self.frozen = False
        self.dawn = False
        self.noon = False
        self.counts = {}                       # contatori per la dashboard
        # i fiumi passano in queste celle grandi
        self.river_cells = np.zeros(shape, bool)
        if world.has_rivers:
            n = C.ENV_CELL // C.FOOD_CELL
            r = world.river[:self.ew * n, :self.eh * n].reshape(self.ew, n, self.eh, n)
            self.river_cells = r.any(axis=(1, 3))

    # --- tempo ------------------------------------------------------------
    def phase(self):
        t = self.world.tick
        day = (t % C.DAY_LENGTH) / C.DAY_LENGTH          # 0 = mezzanotte, 0.5 = mezzogiorno
        return day, math.sin(2 * math.pi * t / C.SEASON_LENGTH)

    def season_name(self):
        a = (self.world.tick % C.SEASON_LENGTH) / C.SEASON_LENGTH
        return ("primavera", "estate", "autunno", "inverno")[int(a * 4) % 4]

    # --- campi ------------------------------------------------------------
    def update(self, bac, ci, cj, k):
        from environment import _blur
        w = self.world
        env = w.env
        day, self.season = self.phase()
        # 0 di notte, 1 a mezzogiorno; d'estate il giorno è più lungo
        self.light = min(1.0, max(0.0, -math.cos(2 * math.pi * day) + C.DAY_LEN_SEASON * self.season))
        self.dawn = abs(day - 0.25) < k / C.DAY_LENGTH
        self.noon = abs(day - 0.5) < 0.06
        # STAGIONI: temperatura e fiumi più freschi
        ev = w.event["nome"] if w.event else None
        shift = (-C.ICE_AGE_COLD if ev == "glaciazione" else C.HEATWAVE_HOT if ev == "ondata di calore" else 0.0)
        env.temp = np.clip(env.temp_base + C.SEASON_TEMP * self.season + shift
                           - C.NIGHT_COLD * (1.0 - self.light)          # NOTTI FREDDE
                           - C.RIVER_COOL * self.river_cells, 0.0, 1.0)
        self.frozen = self.season < -0.8
        w.regrow_season = 1.0 + C.SEASON_REGROW * self.season
        # pozze stagionali (solo se non c'è un evento che le ha già cambiate)
        if w.event is None and w.tick % (C.SEASON_LENGTH // 24) < k and w.ponds_base:
            f = 1.0 - C.POND_SEASON * self.season
            w.ponds = [(x, y, r * f) for x, y, r in w.ponds_base]
            w._set_pond_arr()
        n = len(bac)
        if n:
            g = [b.genome.genes for b in bac]
            active = np.fromiter((not (b.dormant or b.spore or b.persister) for b in bac), bool, n)
            aer = np.fromiter((x["aerobic"] for x in g), float, n) * active
            pho = np.fromiter((x["photo"] for x in g), float, n) * active
            sid = np.fromiter((x["siderophore"] for x in g), float, n) * active
            pro = np.fromiter((x["protease"] for x in g), float, n) * active
            lip = np.fromiter((x["lipase"] for x in g), float, n) * active
            ferm = np.fromiter((b.fermented for b in bac), float, n)
            for b in bac:
                b.fermented = 0.0
        else:
            aer = pho = sid = pro = lip = ferm = np.zeros(0)
        shape = (self.ew, self.eh)
        # OSSIGENO: entra dall'aria e dai fiumi, consumato da chi respira, prodotto dai fotosintetici
        use = np.zeros(shape)
        np.add.at(use, (ci, cj), aer * C.O2_CONSUME * k)
        make = np.zeros(shape)
        np.add.at(make, (ci, cj), pho * C.O2_PHOTO * self.light * k)
        o2 = self.oxygen + C.O2_SUPPLY * (1.0 - self.oxygen) + C.O2_RIVER * self.river_cells * (1 - self.oxygen)
        o2 = o2 - use + make
        self.oxygen = np.clip(_blur(o2, C.O2_DIFFUSION), 0.0, 1.0)
        # ACETATO: prodotto dai fermentatori, si degrada, acidifica
        ac = np.zeros(shape)
        np.add.at(ac, (ci, cj), ferm * C.ACETATE_MAKE)
        self.acetate = _blur(self.acetate * C.ACETATE_DECAY + ac, 1)
        env.ph = np.clip(env.ph - C.ACETATE_ACID * self.acetate, 0.0, 1.0)
        # SIDEROFORI (bene pubblico) ed ESOENZIMI per cella
        sd = np.zeros(shape)
        np.add.at(sd, (ci, cj), sid)
        self.siderophore = _blur(sd, 1)
        ex = np.zeros((2,) + shape)
        np.add.at(ex[0], (ci, cj), pro)
        np.add.at(ex[1], (ci, cj), lip)
        cnt = np.zeros(shape)
        np.add.at(cnt, (ci, cj), active.astype(float))
        self.exo = ex / np.maximum(cnt, 1.0)
        # SEGNALI DI MORTE
        self.necromone *= C.NECROMONE_DECAY

    def on_death(self, b):
        w = self.world
        i, j = w.env.cell(b.x, b.y)
        self.necromone[i, j] += C.NECROMONE_PER_DEATH
        # SUICIDIO ALTRUISTA (colicine): chi produce tante batteriocine morendo le libera
        if (not b.predator and b.genome["bacteriocin"] > 0.6 and b.cause not in ("divisione", "predato", "protozoo")
                and b.colony < w.colonies.field.shape[0]):
            w.colonies.field[b.colony, i, j] += C.COLICIN_BURST * b.genome["bacteriocin"]
            self.counts["colicine"] = self.counts.get("colicine", 0) + 1

    # --- effetti sul singolo batterio (ogni ENV_UPDATE_EVERY tick) ---------
    def cell(self, b, i, j, k):
        """Calcola i fattori che il batterio userà nei prossimi tick."""
        w = self.world
        env = w.env
        g = b.genome
        km = C.CARNIVORE_METABOLISM if b.predator else 1.0
        T = env.temp[i, j]
        # Q10: metabolismo e crescita dipendono dalla temperatura
        q = C.Q10 ** ((T - 0.5) * 2.0)
        metab = q
        grow = q
        speed = 1.0 - C.COLD_SPEED * max(0.0, 0.5 - T) * 2.0
        if T < C.COLD_DORMANCY:
            metab *= 0.6
        # senescenza
        f_age = b.age / max(1.0, b.lifespan)
        if f_age > C.SENESCENCE_START:
            metab *= 1.0 + C.SENESCENCE_COST * (f_age - C.SENESCENCE_START) / (1 - C.SENESCENCE_START)
        # shock termico
        b.heat_shock = abs(T - g["temp_opt"] - b.temp_shift) > C.HEAT_SHOCK
        if b.heat_shock:
            metab *= C.HEAT_SHOCK_METAB
        # risposta stringente
        food = env.chemo[i, j]
        if b.hunger > C.STRINGENT_HUNGER and food < 0.1:
            metab *= C.STRINGENT_METAB
            grow *= 0.5
        # ibridi tra genitori lontani
        if b.hybrid_far:
            metab *= 1.0 + C.HYBRID_FAR_PENALTY
        # persistenti
        if b.persister:
            b.persister -= k
            metab *= C.PERSISTER_METAB
            if b.persister <= 0:
                b.persister = 0
                b.log(w.tick, "la cellula persistente si risveglia")
        b.bio_metab = metab
        b.bio_q = q
        b.bio_divsize = 1.0 + C.GROWTH_LAW * min(1.0, env.chemo[i, j] / C.FOOD_MAX)
        if b.stressed > 0:
            b.stressed -= k
        b.bio_grow = grow * (C.LAG_GROWTH if b.age < C.LAG_TICKS else 1.0)
        if b.colony < len(w.colonies.list) and 0 < w.colonies.list[b.colony].alive < C.ALLEE_MIN:
            b.bio_grow *= C.ALLEE_GROWTH            # EFFETTO ALLEE
        if g["photo"] > 0.5 and self.light <= 0:
            b.bio_metab *= C.CIRCADIAN_REST          # OROLOGIO CIRCADIANO
        # OSSIGENO: resa della respirazione o della fermentazione
        o2 = self.oxygen[i, j]
        aer = g["aerobic"]
        b.bio_yield = C.FERMENT_YIELD * (1 - aer) + aer * (C.FERMENT_YIELD + C.AEROBIC_YIELD * o2) - (
            aer * C.FERMENT_YIELD * (1 - o2) * 0.5)
        dmg = 0.0
        if aer < 0.2 and o2 > 0.6 and not b.predator:
            dmg += C.O2_DAMAGE * (o2 - 0.6) * k
        # CROSS-FEEDING: chi respira mangia l'acetato
        ac = self.acetate[i, j]
        if ac > 0.01 and aer > 0.5 and not b.predator and not b.dormant:
            take = min(ac, C.ACETATE_GAIN * aer * k)
            self.acetate[i, j] -= take * 0.5
            b.energy = min(b.max_energy, b.energy + take * 10)
            self.counts["acetato"] = self.counts.get("acetato", 0) + 1
        # FOTOSINTESI
        if g["photo"] > 0.1 and self.light > 0 and not b.dormant:
            # (OMBRA: in mezzo alla folla arriva meno luce)
            b.energy = min(b.max_energy, b.energy + C.PHOTO_GAIN * g["photo"] * self.light * k
                           / (1.0 + C.SHADE * b.neighbors))
        # UV di mezzogiorno
        b.uv = self.noon and not b.biofilm
        if b.uv:
            dmg += C.UV_DAMAGE * (1 - g["pigment"]) * k * km
        # FERRO: limita la crescita; i siderofori della cella aiutano tutti
        iron = min(1.0, self.iron[i, j] * (1 + C.IRON_GAIN_SID * min(1.0, self.siderophore[i, j] / 3)))
        b.iron_f = C.IRON_MIN_GROWTH + (1 - C.IRON_MIN_GROWTH) * iron
        b.bio_grow *= b.iron_f
        # ESOENZIMI condivisi e temperatura degli enzimi
        b.exo = (float(self.exo[0, i, j]), float(self.exo[1, i, j]))
        b.enzyme_temp = 1.0 - C.TEMP_ENZYME * min(1.0, abs(T - g["temp_opt"]) * 2)
        # SCIAME
        b.swarmer = (b.quorum and food > C.SWARM_FOOD and not b.biofilm and not b.predator)
        if b.swarmer:
            speed *= C.SWARM_SPEED
        # matrice del biofilm di altre colonie (si legge dal segnale di quorum)
        if not b.biofilm and env.signal[i, j] > C.QUORUM_THRESHOLD * 2 and w.colonies.field[b.colony, i, j] < 0.5 \
                and w.colonies.field[:len(w.colonies.list), i, j].max() > 2:
            speed *= C.EPS_SLOW
        b.bio_speed = speed
        # TASSIE: aerotassi, termotassi, chemorepulsione
        bx = by = 0.0
        i0, i1 = max(i - 1, 0), min(i + 1, self.ew - 1)
        j0, j1 = max(j - 1, 0), min(j + 1, self.eh - 1)
        sign = 1.0 if aer > 0.5 else -1.0
        bx += sign * (self.oxygen[i1, j] - self.oxygen[i0, j])
        by += sign * (self.oxygen[i, j1] - self.oxygen[i, j0])
        dT = g["temp_opt"] - T
        bx += dT * (env.temp[i1, j] - env.temp[i0, j]) * 4
        by += dT * (env.temp[i, j1] - env.temp[i, j0]) * 4
        if not b.predator:
            nec = self.necromone[i1, j] - self.necromone[i0, j], self.necromone[i, j1] - self.necromone[i, j0]
            bx -= nec[0]
            by -= nec[1]
            if self.necromone[i, j] > C.NECROMONE_AVOID * 3 and b.alarm < 0.3:
                b.alarm = 0.35          # allarme chimico: tanto odore di morte qui
                b.alarm_x, b.alarm_y = b.x + random.uniform(-20, 20), b.y + random.uniform(-20, 20)
                b.alarm_hops = C.ALARM_HOPS
            nc = len(w.colonies.list)
            if nc > 1:
                fld = w.colonies.field
                ex_ = fld[:nc, i1, j] - fld[:nc, i0, j]
                ey_ = fld[:nc, i, j1] - fld[:nc, i, j0]
                for c in range(nc):
                    if c != b.colony and not w.colonies.allied(c, b.colony):
                        bx -= ex_[c] * 0.2
                        by -= ey_[c] * 0.2
        b.bio_bias = (bx, by) if (bx or by) else None
        # PERDITA DEL PLASMIDE delle batteriocine senza nemici intorno
        if not b.predator and g["bacteriocin"] > 0.05 and random.random() < 0.05:
            nc = len(w.colonies.list)
            fld = w.colonies.field[:nc, i, j]
            enemy = any(fld[c] > 0.5 for c in range(nc) if c != b.colony)
            if not enemy:
                g.genes["bacteriocin"] = max(0.0, g["bacteriocin"] - C.PLASMID_LOSS)
                if g["bacteriocin"] < 0.05:
                    g.genes["bacteriocin"] = 0.0          # plasmide perso del tutto
                if g["bacteriocin"] == 0.0 and random.random() < C.TA_KILL:
                    # DIPENDENZA DAL PLASMIDE: l'antitossina finisce, la tossina resta
                    b.log(w.tick, "perde il plasmide: il sistema tossina-antitossina lo uccide")
                    b.die("dipendenza dal plasmide")
                    w.natura.count("morti per dipendenza dal plasmide")
                    return dmg
        # RUGIADA
        if self.dawn:
            b.water = min(1.0, b.water + C.DEW_WATER * 50)
        # FATICA (recupero)
        b.fatigue = max(0.0, b.fatigue - C.FATIGUE_RECOVER * k)
        return dmg


# secondo blocco (natura.py): numerato di seguito a questo
from natura import MIGLIORIE_NATURA  # noqa: E402
MIGLIORIE += MIGLIORIE_NATURA
# stessi gruppi vicini (l'ordine dentro ogni gruppo resta quello di scrittura)
_first = {}
for _g, _t, _d in MIGLIORIE:
    _first.setdefault(_g, len(_first))
MIGLIORIE.sort(key=lambda m: _first[m[0]])
