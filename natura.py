"""NATURA: secondo blocco di migliorie prese dai batteri veri.

Come biology.py, ogni regola è nella lista MIGLIORIE_NATURA (che biology.py
aggiunge alla sua lista MIGLIORIE, così il manuale e la dashboard le numerano
tutte insieme). Qui ci sono:

  - Bdellovibrio: piccoli batteri predatori che entrano nella preda, la
    mangiano da dentro e ne escono in tanti (solo prede Gram-negative);
  - fagi temperati (lisogenia), suicidio altruista, lisi che nutre;
  - parete di Gram, capsula, siringa molecolare T6SS;
  - azoto del terreno e azotofissatori; legge del minimo;
  - umidità del terreno, evaporazione, sale e osmoprotettori, sorgente calda;
  - acclimatazione, shock da freddo, fase stazionaria (RpoS);
  - corpi fruttiferi, vento sulle spore, trasformazione dal DNA dei morti;
  - record e indice di diversità per osservare.

Tutti i numeri sono in config.py (sezione "Natura").
"""
import math
import random

import numpy as np

import config as C


MIGLIORIE_NATURA = [
    # (gruppo, titolo, descrizione)
    ("Bdellovibrio", "Arrivano i Bdellovibrio", "Piccolissimi batteri predatori arrivano dall'esterno e cercano prede."),
    ("Bdellovibrio", "Nuotatori velocissimi", "Il Bdellovibrio nuota molto più veloce dei batteri normali e punta la preda più vicina."),
    ("Bdellovibrio", "Bdelloplasto", "Entrato nella preda, la gonfia e la ferma: la preda non si muove, non mangia e non si divide più."),
    ("Bdellovibrio", "Esplosione della progenie", "Dopo un po' la preda muore e ne escono diversi Bdellovibrio nuovi."),
    ("Bdellovibrio", "Fame del Bdellovibrio", "Senza una preda per troppo tempo il Bdellovibrio libero muore."),
    ("Bdellovibrio", "Solo prede Gram-negative", "I batteri Gram-positivi (parete spessa) sono immuni al Bdellovibrio."),
    ("Parete e capsula", "Gram-positivi resistono alla secchezza", "La parete spessa fa perdere meno acqua."),
    ("Parete e capsula", "Gram-negativi resistono agli antibiotici", "La membrana esterna protegge dalla pioggia di antibiotici; i Gram-positivi soffrono di più."),
    ("Parete e capsula", "Colicine contro i Gram-negativi", "Le batteriocine colpiscono meno i Gram-positivi."),
    ("Parete e capsula", "Costo della parete spessa", "Una parete di Gram-positivo costa energia per tick."),
    ("Parete e capsula", "Capsula contro i protozoi", "La capsula viscida fa scivolare via il morso dei protozoi."),
    ("Parete e capsula", "Capsula contro i fagi", "La capsula nasconde i recettori: meno infezioni da fago."),
    ("Parete e capsula", "Capsula contro la secchezza", "La capsula trattiene l'acqua."),
    ("Parete e capsula", "Capsula contro il Bdellovibrio", "Il Bdellovibrio a volte non riesce a bucare la capsula."),
    ("Parete e capsula", "Capsula pesante", "La capsula costa energia e rallenta il nuoto."),
    ("Guerra a contatto", "Siringa molecolare (T6SS)", "A contatto con un batterio di una colonia nemica gli inietta una tossina."),
    ("Guerra a contatto", "Immunità del T6SS", "La siringa non colpisce i compagni di colonia né gli alleati."),
    ("Guerra a contatto", "Costo del T6SS", "Tenere carica la siringa costa energia."),
    ("Fagi temperati", "Lisogenia", "Un fago a volte non uccide l'ospite: si nasconde nel suo DNA come profago."),
    ("Fagi temperati", "Immunità da superinfezione", "Chi porta un profago non può essere infettato da altri fagi."),
    ("Fagi temperati", "Induzione da stress", "Con la risposta SOS (danni, raggi UV) il profago si risveglia, uccide l'ospite e libera fagi."),
    ("Fagi temperati", "Induzione spontanea", "Raramente il profago si risveglia anche senza stress: i fagi liberati colpiscono i vicini senza profago (arma biologica)."),
    ("Fagi temperati", "Conversione lisogenica", "I geni del profago danno all'ospite un piccolo vantaggio nella resa."),
    ("Fagi temperati", "Profago ereditato", "Le figlie ereditano il profago."),
    ("Fagi temperati", "Suicidio altruista (Abi)", "Una cellula resistente appena infettata si uccide prima che il fago si moltiplichi: salva le vicine."),
    ("Fagi temperati", "La lisi nutre", "Quando un fago fa esplodere una cellula, il suo contenuto diventa cibo."),
    ("Azoto", "Azoto nel terreno", "Ogni zona ha una sua quantità di azoto, che serve per crescere."),
    ("Azoto", "Consumo di azoto", "Dove vivono tanti batteri l'azoto si consuma."),
    ("Azoto", "Azotofissatori", "Il gene azotofissatore cattura l'azoto dall'aria e lo rilascia nel terreno, per sé e per i vicini."),
    ("Azoto", "Nitrogenasi e ossigeno", "La nitrogenasi non funziona con tanto ossigeno: si fissa azoto dove l'ossigeno è poco o nel biofilm."),
    ("Azoto", "Legge del minimo", "La crescita dipende dal nutriente più scarso tra ferro e azoto, non dalla somma."),
    ("Azoto", "Fulmini e pioggia", "La pioggia (con i suoi fulmini) porta azoto nel terreno."),
    ("Acqua e sale", "Umidità del terreno", "Vicino a pozze e fiumi il terreno è umido; nel deserto è secco."),
    ("Acqua e sale", "Nuotare nel secco", "Senza un velo d'acqua si nuota più piano."),
    ("Acqua e sale", "Evaporazione", "Con il caldo si perde più acqua."),
    ("Acqua e sale", "Saline", "Una zona del campo è salata (una salina)."),
    ("Acqua e sale", "Pozze salmastre d'estate", "D'estate le pozze evaporano e la riva diventa salata."),
    ("Acqua e sale", "Osmoprotettori", "Il gene osmoprotettore protegge dal sale (soluti compatibili), ma costa."),
    ("Temperatura", "Sorgente calda", "In un punto del campo sgorga acqua calda: ci vivono bene i termofili."),
    ("Temperatura", "Minerali della sorgente", "Vicino alla sorgente calda il terreno è ricco di ferro."),
    ("Temperatura", "Ombra", "In mezzo alla folla arriva meno luce: i fotosintetici rendono meno."),
    ("Temperatura", "Acclimatazione", "Restando a lungo a una temperatura la membrana si adatta: lo stress termico cala."),
    ("Temperatura", "Shock da freddo", "Un calo improvviso di temperatura rallenta il batterio per un po'."),
    ("Fame", "Fase stazionaria (RpoS)", "Dopo una lunga fame il batterio si irrobustisce: subisce meno danni."),
    ("Fame", "Metabolismo da fase stazionaria", "In fase stazionaria consuma meno e cresce più piano."),
    ("Fame", "Cannibalismo prima della spora", "Invece di diventare spora, un batterio affamato uccide una sorella della sua colonia e ne usa l'energia (come Bacillus subtilis)."),
    ("Fame", "Flagelli persi nel biofilm", "Nel biofilm i flagelli non servono: la velocità costa meno."),
    ("Spore", "Corpi fruttiferi", "Con la fame, in quorum, i batteri si radunano verso il centro della colonia (come i mixobatteri)."),
    ("Spore", "Spore del corpo fruttifero", "Le spore nate in gruppo invecchiano più lentamente."),
    ("Spore", "Vento sulle spore", "Il vento solleva le spore e le porta lontano, anche oltre i fiumi."),
    ("Genetica", "Dipendenza dal plasmide", "Chi perde del tutto il plasmide delle batteriocine può morire (sistema tossina-antitossina)."),
    ("Genetica", "Competenza in carestia", "Un batterio affamato diventa competente: può prendere DNA dall'ambiente."),
    ("Genetica", "DNA dei morti", "Il DNA preso dai cadaveri vicini porta un gene del morto (trasformazione naturale)."),
    ("Protozoi", "Protozoi che evolvono la velocità", "Alla divisione la velocità dei protozoi muta; essere veloci costa (corsa agli armamenti)."),
    ("Protozoi", "Protozoi che evolvono i gusti", "Alla divisione cambia anche quanto il protozoo preferisce le prede piccole."),
    ("Zolfo e riciclo", "Zolfo della sorgente", "Attorno alla sorgente calda c'è zolfo."),
    ("Zolfo e riciclo", "Chemiolitotrofi", "Il gene zolfo ricava energia dallo zolfo, senza cibo (come i batteri delle sorgenti calde)."),
    ("Zolfo e riciclo", "Costo degli enzimi dello zolfo", "Il gene zolfo costa energia anche dove lo zolfo non c'è."),
    ("Zolfo e riciclo", "I cadaveri restituiscono azoto e ferro", "Un cadavere che si decompone arricchisce il terreno."),
    ("Zolfo e riciclo", "I protozoi concimano", "A ogni boccone un protozoo espelle azoto (anello microbico)."),
    ("Fagi temperati", "Uccidi il vincitore", "I fagi colpiscono di più le specie più comuni: nessuna specie domina a lungo."),
    ("Fagi temperati", "Raggi UV contro i fagi", "A mezzogiorno gli UV distruggono una parte dei fagi liberi."),
    ("Fagi temperati", "Vescicole esca", "I Gram-negativi in gruppo liberano vescicole che fanno da esca ai fagi."),
    ("Difese", "Beta-lattamasi (bene pubblico)", "I resistenti distruggono le tossine della loro zona: proteggono anche i vicini."),
    ("Difese", "Resistenza regolata", "Senza tossine né fagi intorno la resistenza si spegne in parte e costa meno."),
    ("Difese", "Persistenti da stress", "Le figlie di una madre stressata nascono più spesso persistenti."),
    ("Difese", "Variazione di fase", "Raramente una figlia accende o spegne la capsula di colpo (scommessa sul futuro)."),
    ("Difese", "Capsula contro il pilo", "La capsula ostacola il pilo: meno incroci e scambi di geni."),
    ("Segnali", "Spegnitori di quorum", "Il gene spegnitore distrugge i segnali delle altre colonie: lì non formano biofilm."),
    ("Segnali", "Costo dello spegnitore", "Produrre la lattonasi costa energia."),
    ("Segnali", "Onde di potassio", "Nel biofilm senza cibo le cellule rallentano insieme il metabolismo per resistere."),
    ("Segnali", "Antibiotici in fase stazionaria", "Le cellule in fase stazionaria producono più batteriocine (metabolismo secondario)."),
    ("Tassie", "Verso l'azoto", "Chi è limitato dall'azoto vira verso dove ce n'è di più."),
    ("Tassie", "Lontano dal sale", "Chi non ha osmoprotettori vira lontano dal sale."),
    ("Tassie", "Verso l'umido", "Chi ha sete vira verso il terreno umido."),
    ("Spore", "Germinazione scaglionata", "Ogni spora germina a una soglia di cibo un po' diversa (non tutte insieme)."),
    ("Spore", "Vento di stagione", "Il vento ha una direzione prevalente che cambia con le stagioni."),
    ("Tempo", "Notti fredde", "Di notte la temperatura scende."),
    ("Tempo", "Giorni lunghi d'estate", "D'estate c'è luce più a lungo, d'inverno meno."),
    ("Tempo", "Pioggia che fa fiorire", "Dopo la pioggia le oasi ricrescono di colpo."),
    ("Protozoi", "Prede velenose", "I protozoi evitano i batteri che producono tossine."),
    ("Protozoi", "Cisti col freddo", "Al freddo i protozoi si chiudono in cisti."),
    ("Osservazione", "Rete alimentare", "La scheda Biologia mostra chi ha mangiato chi (carnivori, protozoi, Bdellovibrio, cacciatori)."),
    ("Osservazione", "Prima traversata", "Quando una colonia attraversa un fiume per la prima volta compare una notizia."),
    ("Osservazione", "Notizie in diretta", "In alto a sinistra scorrono gli ultimi fatti importanti (alleanze, guerre, arrivi, record)."),
    ("Osservazione", "Record", "La dashboard tiene i record: batterio più vecchio, più fiumi attraversati, generazione più lontana."),
    ("Osservazione", "Indice di diversità", "Indice di Shannon delle specie, con il suo grafico."),
    ("Osservazione", "Foto del campo", "F12 salva una foto della finestra in esportazioni/."),
    ("Osservazione", "Contatori della natura", "La scheda Biologia conta Bdellovibrio, profagi, colpi di siringa, azoto fissato e altro."),
]


class Natura:
    sp_frac = {}            # frazione di ogni specie (uccidi il vincitore)
    quench_max = None       # spegnitori di quorum per cella
    quench_col = None
    def __init__(self, world):
        self.world = world
        env = world.env
        self.ew, self.eh = env.ew, env.eh
        shape = (self.ew, self.eh)
        rng = np.random.default_rng(random.randrange(1 << 30))
        # AZOTO: un po' diverso da zona a zona
        self.nitrogen = np.clip(C.N_BASE + 0.25 * (rng.random(shape) - 0.5), 0.05, 1.0)
        self.moisture = np.zeros(shape)
        self.salt = np.zeros(shape)
        self.salt_base = np.zeros(shape)
        self.bdellos = []          # [x, y, rotta, vita] dei Bdellovibrio liberi
        self.bdello_next = C.BDELLO_FIRST
        self.counts = {}
        self.news = []             # (tick, testo) per le notizie in diretta
        self.records = {}
        ii, jj = np.meshgrid(np.arange(self.ew), np.arange(self.eh), indexing="ij")
        # SALINA: una zona salata lontana dal centro
        si, sj = rng.integers(0, self.ew), rng.integers(0, self.eh)
        d2 = (ii - si) ** 2 + (jj - sj) ** 2
        self.salt_base = C.SALINA_SALT * np.exp(-d2 / (2 * C.SALINA_RADIUS ** 2))
        self.salina = (si, sj)
        # SORGENTE CALDA: alza la temperatura di base e arricchisce di ferro
        hi, hj = rng.integers(0, self.ew), rng.integers(0, self.eh)
        d2 = (ii - hi) ** 2 + (jj - hj) ** 2
        bump = np.exp(-d2 / (2 * C.HOT_SPRING_RADIUS ** 2))
        env.temp_base = np.clip(env.temp_base + C.HOT_SPRING_HEAT * bump, 0.0, 1.0)
        env.temp = env.temp_base.copy()
        self.spring = (hi, hj)
        self.spring_bump = bump
        self.sulfur = C.SULFUR_MAX * bump              # ZOLFO della sorgente
        self.wind_dir = random.uniform(0, 2 * math.pi)
        self.wind_season = 0
        self.crossed_cols = set()
        if hasattr(world, "bio"):
            world.bio.iron = np.clip(world.bio.iron + C.HOT_SPRING_IRON * bump, 0.0, 1.0)
        self._moisture()

    def note(self, text):
        self.news.append((self.world.tick, text))
        self.news = self.news[-C.NEWS_KEEP:]

    def count(self, key, n=1):
        self.counts[key] = self.counts.get(key, 0) + n

    # --- campi ------------------------------------------------------------
    def _moisture(self):
        """UMIDITÀ: 1 sulle pozze e sui fiumi, cala con la distanza."""
        w = self.world
        wet = np.zeros((self.ew, self.eh))
        for x, y, r in w.ponds:
            i, j = w.env.cell(x, y)
            wet[i, j] = 1.0
        if w.has_rivers and hasattr(w, "bio"):
            wet = np.maximum(wet, w.bio.river_cells.astype(float))
        m = wet
        for _ in range(C.MOIST_SPREAD):
            # si allarga di una cella a ogni passo, calando un po'
            d = m.copy()
            d[1:, :] = np.maximum(d[1:, :], m[:-1, :])
            d[:-1, :] = np.maximum(d[:-1, :], m[1:, :])
            d[:, 1:] = np.maximum(d[:, 1:], m[:, :-1])
            d[:, :-1] = np.maximum(d[:, :-1], m[:, 1:])
            m = np.maximum(m, d * C.MOIST_DECAY)
        self.moisture = np.clip(m, 0.0, 1.0)
        self.wet = wet

    def update(self, bac, ci, cj, k):
        """Ogni ENV_UPDATE_EVERY tick: azoto, umidità, sale, vento."""
        from environment import _blur
        w = self.world
        bio = w.bio
        if w.tick % C.MOIST_EVERY < k:
            self._moisture()
        ev = w.event["nome"] if w.event else None
        moist = self.moisture
        if ev in ("pioggia", "inondazione"):
            moist = np.maximum(moist, 0.9)
        if bio.dawn:
            moist = np.minimum(1.0, moist + C.DEW_MOIST)
        self.moist_now = moist
        # SALE: salina fissa + rive delle pozze che evaporano d'estate
        self.salt = self.salt_base + C.POND_SALT * max(0.0, bio.season) * _blur(self.wet, 1) * 3
        # AZOTO: si consuma dove si cresce, torna piano; i fissatori lo aggiungono
        n = len(bac)
        use = np.zeros((self.ew, self.eh))
        fix = np.zeros((self.ew, self.eh))
        if n:
            act = np.fromiter((not (b.dormant or b.spore) for b in bac), float, n)
            nf = np.fromiter((b.genome.genes.get("nfix", 0.0) for b in bac), float, n)
            np.add.at(use, (ci, cj), act * C.N_USE * k)
            o2 = bio.oxygen[ci, cj]
            bf = np.fromiter((b.biofilm for b in bac), float, n)
            eff = np.maximum(1.0 - o2, bf)            # nitrogenasi: niente ossigeno
            np.add.at(fix, (ci, cj), act * nf * eff * C.N_FIX * k)
            self.count("azoto fissato", float(fix.sum()))
        self.nitrogen = np.clip(self.nitrogen - use + fix + C.N_REGEN * (C.N_BASE - self.nitrogen) * k
                                + (C.N_RAIN if ev == "pioggia" else 0.0), 0.0, 1.0)
        # RAGGI UV contro i fagi
        if bio.noon:
            w.env.phage *= 1.0 - C.UV_PHAGE
        # BETA-LATTAMASI: i resistenti distruggono le tossine della zona
        if n:
            res = np.fromiter((b.genome.genes["resistance"] for b in bac), float, n) * act
            deg = np.zeros((self.ew, self.eh))
            np.add.at(deg, (ci, cj), res * C.TOXIN_DEGRADE * k)
            w.env.toxin = np.maximum(0.0, w.env.toxin - deg)
            # SPEGNITORI DI QUORUM: per ogni cella la colonia che spegne di più
            nc = max(1, len(w.colonies.list))
            qu = np.fromiter((b.genome.genes.get("quench", 0.0) for b in bac), float, n) * act
            col = np.fromiter((min(b.colony, nc - 1) for b in bac), int, n)
            q = np.zeros((nc, self.ew, self.eh))
            np.add.at(q, (col, ci, cj), qu)
            self.quench_max = q.max(axis=0)
            self.quench_col = q.argmax(axis=0)
        # VENTO DI STAGIONE: cambia direzione a ogni stagione
        season = int((w.tick % C.SEASON_LENGTH) / C.SEASON_LENGTH * 4)
        if season != self.wind_season:
            self.wind_season = season
            self.wind_dir += random.gauss(C.WIND_SEASON_TURN, 0.5)
        # VENTO: solleva qualche spora e la porta lontano
        for b in bac:
            if b.spore and random.random() < C.WIND_CHANCE * k:
                a = self.wind_dir + random.gauss(0, 0.5)
                d = random.uniform(C.WIND_MIN, C.WIND_MAX)
                b.x = min(max(b.x + math.cos(a) * d, 5), C.WORLD_W - 5)
                b.y = min(max(b.y + math.sin(a) * d, 5), C.WORLD_H - 5)
                self.count("spore nel vento")
                b.log(w.tick, f"la spora è portata dal vento a {d:.0f} px")

    # --- effetti sul singolo batterio -------------------------------------
    def cell(self, b, i, j, k):
        """Fattori e danni per il batterio (dopo biology.cell). Restituisce il danno."""
        w = self.world
        g = b.genome
        T = w.env.temp[i, j]
        dmg = 0.0
        # AZOTO e LEGGE DEL MINIMO (con il ferro calcolato da biology.py)
        nfac = C.N_MIN_GROWTH + (1 - C.N_MIN_GROWTH) * min(1.0, self.nitrogen[i, j] / C.N_BASE)
        iron = b.iron_f
        b.bio_grow *= min(nfac, iron) / max(iron, 1e-6)
        # UMIDITÀ ed EVAPORAZIONE
        moist = self.moist_now[i, j]
        b.bio_speed *= C.MOIST_MIN_SPEED + (1 - C.MOIST_MIN_SPEED) * moist
        b.dry_k = ((1 + C.EVAPORATION * max(0.0, T - 0.5) * 2)
                   * (1 - C.GRAM_DRY * g["gram"]) * (1 - C.CAPSULE_DRY * g["capsule"])
                   * (1 - C.MOIST_SAVE * moist))
        # CAPSULA: rallenta
        b.bio_speed *= 1 - C.CAPSULE_SLOW * g["capsule"]
        # CHEMIOLITOTROFI: energia dallo zolfo
        if g["sulfur"] > 0.1 and self.sulfur[i, j] > 0.05:
            b.energy = min(b.max_energy, b.energy + C.SULFUR_GAIN * g["sulfur"] * self.sulfur[i, j] * k)
        # RESISTENZA REGOLATA: senza minacce si spegne in parte
        b.res_k = 1.0 if (w.env.toxin[i, j] > 0.05 or w.env.phage[i, j] > 0.5) else C.INDUCIBLE_SAVE
        # ONDE DI POTASSIO nel biofilm affamato
        if b.biofilm and w.env.chemo[i, j] < C.BIOFILM_FOOD * 2:
            b.bio_metab *= C.K_WAVE_SAVE
        # TASSIE: azoto (se è l'azoto a mancare), sale, umido (se ha sete)
        i0, i1 = max(i - 1, 0), min(i + 1, self.ew - 1)
        j0, j1 = max(j - 1, 0), min(j + 1, self.eh - 1)
        bx, by = b.bio_bias or (0.0, 0.0)
        if nfac < iron:
            bx += C.N_TAXIS * (self.nitrogen[i1, j] - self.nitrogen[i0, j])
            by += C.N_TAXIS * (self.nitrogen[i, j1] - self.nitrogen[i, j0])
        if self.salt[i, j] > 0.05 and g["osmo"] < 0.5:
            bx -= C.SALT_TAXIS * (self.salt[i1, j] - self.salt[i0, j])
            by -= C.SALT_TAXIS * (self.salt[i, j1] - self.salt[i, j0])
        if b.water < 0.5:
            bx += C.MOIST_TAXIS * (self.moist_now[i1, j] - self.moist_now[i0, j])
            by += C.MOIST_TAXIS * (self.moist_now[i, j1] - self.moist_now[i, j0])
        if bx or by:
            b.bio_bias = (bx, by)
        # SALE
        s = self.salt[i, j]
        if s > g["osmo"] and not b.predator:
            dmg += C.SALT_DAMAGE * (s - g["osmo"]) * k
        # ANTIBIOTICI: i Gram-positivi soffrono di più
        if w.event and w.event["nome"] == "pioggia di antibiotici" and not b.persister:
            dmg += C.ANTIBIOTIC_GRAM * g["gram"] * k
        # ACCLIMATAZIONE e SHOCK DA FREDDO
        if b.acclim is None:
            b.acclim = T
        if T < b.acclim - C.COLD_SHOCK and b.cold_shock <= 0:
            b.cold_shock = C.COLD_SHOCK_TICKS
            self.count("shock da freddo")
        b.acclim += (T - b.acclim) * C.ACCLIM_RATE * k
        b.temp_shift = max(-C.ACCLIM_MAX, min(C.ACCLIM_MAX, b.acclim - g["temp_opt"]))
        if b.cold_shock > 0:
            b.cold_shock -= k
            b.bio_speed *= C.COLD_SHOCK_SPEED
        # FASE STAZIONARIA (RpoS)
        if b.hunger > C.RPOS_HUNGER:
            b.starve_t += k
        else:
            b.starve_t = 0
        was = b.rpos
        b.rpos = b.starve_t > C.RPOS_TICKS
        if b.rpos:
            b.bio_metab *= C.RPOS_METAB
            b.bio_grow *= C.RPOS_GROWTH
            if not was:
                b.log(w.tick, "fame lunga: entra in fase stazionaria (più robusto)")
                self.count("fase stazionaria")
        # CONVERSIONE LISOGENICA e INDUZIONE DEL PROFAGO
        if b.prophage:
            b.bio_yield *= 1 + C.LYSO_BONUS
            p = C.PROPHAGE_SPONT
            if b.filament or b.uv or b.stressed > 0:
                p += C.PROPHAGE_INDUCE
            if random.random() < p * k:
                w.env.phage[i, j] += C.PHAGE_BURST
                w.add_food(b.x, b.y, C.LYSIS_FOOD, radius=1)
                b.log(w.tick, "il profago si risveglia: la cellula esplode liberando fagi")
                b.die("profago")
                self.count("profagi indotti")
                return dmg
        # CORPI FRUTTIFERI: con la fame, in quorum, ci si raduna
        if (not b.predator and b.quorum and b.hunger > C.FRUIT_HUNGER and not b.biofilm
                and w.env.chemo[i, j] < 0.1 and b.colony < len(w.colonies.list)):
            col = w.colonies.list[b.colony]
            dx, dy = col.cx - b.x, col.cy - b.y
            d = math.hypot(dx, dy)
            if 30 < d < C.FRUIT_RANGE:
                bx, by = b.bio_bias or (0.0, 0.0)
                b.bio_bias = (bx + dx / d * C.FRUIT_PULL, by + dy / d * C.FRUIT_PULL)
        # COMPETENZA e TRASFORMAZIONE dal DNA dei morti
        if (not b.predator and b.hunger > C.COMPETENCE_HUNGER and w.corpses
                and random.random() < C.TRANSFORM_CHANCE * k):
            r2 = C.TRANSFORM_RANGE ** 2
            for c in w.corpses:
                if c.genes is not None and (c.x - b.x) ** 2 + (c.y - b.y) ** 2 < r2:
                    from environment import HGT_GENES
                    name = random.choice(HGT_GENES)
                    if name in c.genes:
                        g.genes[name] = c.genes[name]
                        self.count("trasformazioni")
                        b.log(w.tick, f"prende DNA da un cadavere (gene {name})")
                    break
        return dmg

    # --- T6SS (chiamato da World per ogni coppia a contatto) ---------------
    def syringe(self, a, b):
        if random.random() < C.T6SS_FIRE * a.genome["t6ss"]:
            b.energy -= C.T6SS_DAMAGE
            self.count("colpi di siringa")
            if b.energy <= 0 and b.alive and not b.dormant:
                b.die("siringa T6SS")
                a.log(self.world.tick, f"uccide #{b.id} con la siringa molecolare")

    # --- Bdellovibrio (ogni tick) -----------------------------------------
    def step(self):
        w = self.world
        if w.tick >= self.bdello_next and not getattr(w, "arena", False) and w.bacteria:
            if len(self.bdellos) < C.BDELLO_MIN:
                b = random.choice(w.bacteria)
                for _ in range(C.BDELLO_ARRIVE):
                    a = random.uniform(0, 2 * math.pi)
                    self.bdellos.append([b.x + math.cos(a) * C.BDELLO_ARRIVE_DIST,
                                         b.y + math.sin(a) * C.BDELLO_ARRIVE_DIST,
                                         a + math.pi, C.BDELLO_LIFE])
                self.note(f"arrivano {C.BDELLO_ARRIVE} Bdellovibrio")
                self.count("Bdellovibrio arrivati", C.BDELLO_ARRIVE)
            self.bdello_next = w.tick + C.BDELLO_EVERY
        # prede dentro le quali c'è un Bdellovibrio
        for b in w.bacteria:
            if b.bdello:
                b.bdello -= 1
                if b.bdello <= 0 and b.alive:
                    b.die("Bdellovibrio")
                    self.count("uccisi dal Bdellovibrio")
                    for _ in range(C.BDELLO_BURST):
                        if len(self.bdellos) < C.BDELLO_MAX:
                            self.bdellos.append([b.x, b.y, random.uniform(0, 6.283), C.BDELLO_LIFE])
        if not self.bdellos:
            return
        cell = C.BDELLO_VIEW
        grid = {}
        for b in w.bacteria:
            if b.alive and not b.spore and not b.bdello:
                grid.setdefault((int(b.x // cell), int(b.y // cell)), []).append(b)
        keep = []
        v2 = C.BDELLO_VIEW ** 2
        for p in self.bdellos:
            x, y, hd, life = p
            gx, gy = int(x // cell), int(y // cell)
            best, bd = None, v2
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for b in grid.get((gx + dx, gy + dy), ()):
                        d2 = (b.x - x) ** 2 + (b.y - y) ** 2
                        if d2 < bd and b.genome["gram"] < C.GRAM_POSITIVE:
                            best, bd = b, d2
            if best is not None:
                if bd < (best.radius + 2) ** 2:
                    # attacco: la capsula a volte resiste
                    if random.random() < C.CAPSULE_BDELLO * best.genome["capsule"]:
                        hd += math.pi
                    elif not best.bdello:
                        best.bdello = C.BDELLO_TICKS
                        best.log(w.tick, "un Bdellovibrio entra nella cellula (bdelloplasto)")
                        self.count("bdelloplasti")
                        continue                       # il Bdellovibrio è dentro
                else:
                    hd = math.atan2(best.y - y, best.x - x)
            else:
                hd += random.gauss(0, 0.3)
            x += math.cos(hd) * C.BDELLO_SPEED * w.move_scale
            y += math.sin(hd) * C.BDELLO_SPEED * w.move_scale
            if not (0 < x < C.WORLD_W and 0 < y < C.WORLD_H):
                hd += math.pi
                x = min(max(x, 1), C.WORLD_W - 1)
                y = min(max(y, 1), C.WORLD_H - 1)
            life -= 1
            if life > 0:
                keep.append([x, y, hd, life])
        self.bdellos = keep

    # --- osservazione --------------------------------------------------------
    def observe(self):
        """Record e diversità (ogni COLONY_EVERY tick)."""
        w = self.world
        bs = w.bacteria
        if not bs:
            return
        rec = self.records
        old = max(bs, key=lambda b: b.age)
        kids = max(bs, key=lambda b: b.crossed)
        gen = max(bs, key=lambda b: b.generation)
        for key, b, val in (("più vecchio", old, old.age), ("fiumi attraversati", kids, kids.crossed),
                            ("generazione", gen, gen.generation)):
            if val > rec.get(key, (0, 0))[0]:
                first = key not in rec
                rec[key] = (val, b.id, w.tick)
                if not first and w.tick > 1000 and random.random() < 0.3:
                    self.note(f"record {key}: #{b.id} ({val})")
        # INDICE DI SHANNON sulle specie
        cnt = {}
        for b in bs:
            cnt[b.species] = cnt.get(b.species, 0) + 1
        n = len(bs)
        self.sp_frac = {sp: c / n for sp, c in cnt.items()}      # per "uccidi il vincitore"
        self.shannon = -sum(c / n * math.log(c / n) for c in cnt.values())
