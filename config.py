"""
REGOLE DELLA SIMULAZIONE
========================
Tutti i parametri che governano la vita della colonia sono qui, in un solo posto,
così possiamo cambiarli e discuterli senza toccare il resto del codice.

Unità: le distanze sono in pixel, il tempo in "tick" (un passo di simulazione),
l'energia è un numero astratto.
"""

# --- Finestra e mondo ---------------------------------------------------------
WORLD_W = 30000           # larghezza del campo di gioco (pixel virtuali)
WORLD_H = 20000           # altezza del campo di gioco
VIEW_W = 1000             # larghezza della vista (usata solo se non si conosce lo schermo)
VIEW_H = 720              # altezza della vista (idem)
WINDOW_W_FRAC = 0.95      # all'avvio la finestra occupa il 95% della larghezza dello schermo...
WINDOW_H_FRAC = 0.80      # ...e il 80% dell'altezza (la vista è la finestra meno il pannello)
PANEL_W = 300             # pannello laterale con le statistiche
PAN_SPEED = 18            # pixel per fotogramma quando sposti la vista (A/D/W/Z), x4 con MAIUSC
ZOOM_MIN = 0.033          # zoom minimo (vedi tutto il campo)
ZOOM_MAX = 4.0            # zoom massimo (ingrandimento x4)
ZOOM_STEP = 1.15          # fattore per ogni scatto della rotellina o pressione di E/Q
MINIMAP_W = 300           # larghezza della minimappa (in basso a destra della vista)
MINIMAP_H = 200           # altezza della minimappa
FPS = 60                  # fotogrammi al secondo della finestra

# --- Cibo (nutrienti nel terreno di coltura) ----------------------------------
FOOD_CELL = 20            # lato di una cella della griglia dei nutrienti
FOOD_MAX = 1.0            # densità massima di nutriente (per area di 10×10 pixel)
FOOD_UPDATE_EVERY = 8     # la ricrescita viene calcolata ogni N tick (per velocità)

# --- Oasi e deserti -------------------------------------------------------------
# Il cibo esiste solo nelle OASI; tutto il resto del campo è DESERTO.
# Il cibo mangiato NON ricresce dove è stato mangiato: ricresce in un'altra oasi,
# quella dove ci sono meno batteri. Un'oasi svuotata si secca e diventa deserto,
# e al suo posto ne nasce una nuova in un punto lontano del campo.
OASIS_COUNT = 60          # numero di oasi presenti nel campo (costante)
OASIS_CLUSTERS = 5        # le oasi sono raggruppate in questo numero di zone
CLUSTER_RADIUS = 4000     # raggio di una zona di oasi (pixel)
OASIS_RADIUS = (500, 1300) # raggio minimo e massimo di un'oasi (pixel)
OASIS_SPACING = 0.75      # distanza minima tra centri = 0.75 × somma dei raggi (si toccano appena)
OASIS_START_FILL = (0.5, 1.0)  # riempimento iniziale delle oasi (min, max)
FOOD_REGROW_TOTAL = 30.0  # cibo che ricresce in tutto il campo per tick (unità 10×10)
OASIS_MATURE = 0.5        # un'oasi nuova diventa "matura" quando è piena al 50%
OASIS_DEPLETED = 0.1      # un'oasi matura sotto il 10% si secca
OASIS_JUMP = (1500, 4000) # la nuova oasi nasce nella stessa zona, ad almeno 1500 px da quella seccata
FOOD_SMELL_CELL = 250     # griglia del "profumo" delle oasi (chemiotassi a lunga distanza)
FOOD_SMELL_RANGE = 600    # oltre questa distanza il profumo di un'oasi si attenua col quadrato
FOOD_CLICK_AMOUNT = 1.0   # cibo aggiunto con il click sinistro
FOOD_CLICK_RADIUS = 5     # raggio (in celle) del cibo aggiunto col click

# --- Popolazione --------------------------------------------------------------
START_BACTERIA = 40
VEG_POP_CAP = 0.85        # i vegetariani si dividono solo finché la popolazione è sotto l'85% del massimo
MAX_BACTERIA = 1500       # tetto di sicurezza per non bloccare il computer

# --- Energia e metabolismo (MANGIARE) -----------------------------------------
START_ENERGY = 60.0
EAT_RATE = 0.035          # nutriente prelevato per tick, per unità di raggio
FOOD_TO_ENERGY = 40.0     # energia ottenuta da 1.0 di nutriente (poi moltiplicata per l'efficienza)
BASE_METABOLISM = 0.025   # costo fisso per tick, per unità di area (raggio²)
MOVE_COST = 0.02          # costo del movimento (∝ velocità² × raggio): più vai veloce, più consumi
SENSE_COST = 0.0004       # costo di mantenere i sensori (∝ raggio di percezione)

# --- Scatto e riposo ---------------------------------------------------------
SPRINT_BONUS = 0.8        # con lo scatto al massimo la velocità aumenta dell'80% (e il costo ∝ velocità²)
REST_SPEED = 0.12         # sotto questa velocità il batterio è "fermo"
REST_METABOLISM = 0.35    # da fermo il metabolismo di base scende al 35%
REST_RECOVERY = 0.06      # carnivori: energia recuperata per tick da fermo (riserve interne)...
REST_RECOVERY_CAP = 0.25  # ...ma solo fino al 25% dell'energia massima
# Vegetariani: da fermi (sotto il 25%) il metabolismo è coperto dalle riserve
# e in più recuperano questa frazione dell'energia massima per tick
# (da 0 al 25% servono 0.25 / 0.0005 = 500 tick).
VEG_REST_GAIN = 0.0005
EXHAUSTED = 0.10          # sotto il 10% dell'energia un vegetariano è sfinito: si ferma
                          # a recuperare (fugge solo se vede lui stesso un carnivoro)

# --- Crescita -----------------------------------------------------------------
GROWTH_RATE = 0.012       # aumento di raggio per tick quando c'è energia in eccesso
GROWTH_ENERGY_COST = 6.0  # energia spesa per ogni pixel di raggio guadagnato
GROWTH_MIN_ENERGY = 30.0  # sotto questa energia il batterio non cresce
MIN_RADIUS = 3.0          # raggio alla nascita (minimo)

# --- Divisione (MOLTIPLICARSI) ------------------------------------------------
DIVISION_MIN_ENERGY = 40.0  # serve almeno questa energia per dividersi
DIVISION_COST = 10.0        # energia persa nel processo di divisione
DIVISION_COOLDOWN = 120     # tick minimi tra due divisioni

# --- Morte --------------------------------------------------------------------
DEATH_RECYCLE = 0.6       # frazione della "massa" che torna nel terreno come nutriente
TAIL_LENGTH = 2.0         # lunghezza della coda (flagello) in pixel a zoom 1
CORPSE_TICKS = 500        # per quanti tick il cadavere resta sul campo (poi si decompone in nutrienti)
CORPSE_ENERGY = 2.0       # energia contenuta in un cadavere per unità di raggio² (+ l'energia rimasta)

# --- Movimento ----------------------------------------------------------------
MAX_TURN = 0.25           # rotazione massima per tick (radianti)
MOVE_SCALE = 1.0          # moltiplicatore globale della velocità (frecce SU/GIÙ)
FRICTION = 0.85           # attrito del mezzo (velocità mantenuta per tick)
BODY_SCALE = 1.5          # ingombro di un batterio negli urti = 1.5 × raggio (è un bastoncello)
AVOID_RADIUS = 40         # dopo un urto, considera i vicini entro questa distanza
AVOID_DIRECTIONS = 16     # direzioni provate per trovare la via più libera
AVOID_KEEP_HEADING = 0.15 # preferenza per non cambiare troppo direzione
PUSH_STRENGTH = 1.0       # 1 = gli urti separano del tutto i batteri (niente sovrapposizioni)

# --- Genetica (MUTAZIONI) -----------------------------------------------------
# Ogni gene ha (min, max, valore iniziale medio). Alla nascita il figlio copia i
# geni del genitore con piccole variazioni casuali.
GENES = {
    "max_speed":     (0.3, 3.0, 1.2),    # velocità massima
    "sense_radius":  (10., 90., 35.),    # quanto lontano "annusa" il cibo
    "efficiency":    (0.4, 1.4, 0.8),    # resa energetica del cibo
    "division_size": (5.0, 14., 8.0),    # raggio a cui si divide
    "max_age":       (800, 6000, 2500),  # durata massima della vita (tick)
    "diet":          (0.0, 1.0, 0.5),    # dieta da carnivoro: 0 = caccia prede vive, 1 = mangia cadaveri (latente nei vegetariani)
    "hue":           (0.0, 1.0, 0.55),   # colore (solo estetico, utile per vedere le linee genetiche)
    "toxin":         (0.0, 1.0, 0.03),   # produzione di tossine (antibiotici) che colpiscono i vicini
    "resistance":    (0.0, 1.0, 0.05),   # resistenza alle tossine degli altri
    "phage_res":     (0.0, 1.0, 0.05),   # resistenza ai batteriofagi (tipo CRISPR)
    "temp_opt":      (0.0, 1.0, 0.5),    # temperatura preferita (0 = freddo, 1 = caldo)
    "ph_opt":        (0.0, 1.0, 0.5),    # pH preferito (0 = acido, 1 = basico)
    "sporulation":   (0.0, 1.0, 0.4),    # probabilità di diventare spora in carestia
    "curiosity":     (0.0, 1.0, 0.2),    # voglia di esplorare zone nuove invece di sfruttare quella nota
    "sentinel":      (0.0, 1.0, 0.45),   # vegetariani: sopra 0.5 fa la vedetta
    "flank":         (0.0, 1.0, 0.5),    # carnivori: sopra 0.5 taglia la strada alla preda, sotto la insegue
    "camo":          (0.0, 1.0, 0.05),   # mimetismo: più è alto, più da vicino un carnivoro lo vede
    "deceit":        (0.0, 1.0, 0.02),   # vegetariani: tendenza a lanciare falsi allarmi per restare soli sul cibo
    "aggression":    (0.0, 1.0, 0.4),    # vegetariani: sopra 0.5 è un FALCO (lotta per il cibo), sotto una COLOMBA (cede)
    "thanatosis":    (0.0, 1.0, 0.2),    # vegetariani: tendenza a fingersi morto quando un carnivoro è addosso
    "ambush":        (0.0, 1.0, 0.3),    # carnivori: sopra 0.5 tende trappole (aspetta le prede vicino alle pozze)
    "foresight":     (0.0, 1.0, 0.3),    # MODELLO DEGLI ALTRI: quanto anticipa dove andrà la preda o il predatore
    "caste":         (0.0, 1.0, 0.5),    # SPECIALIZZAZIONE nel biofilm: 0 = raccoglitore, 0.5 = riproduttore, 1 = difensore
    "builder":       (0.0, 1.0, 0.2),    # COSTRUZIONE: sopra 0.5 costruisce muri di difesa e coltiva orti
    "eyesight":      (0.0, 1.0, 0.5),    # SENSI: portata degli occhi (sotto 0.1 è cieco)
    "hearing":       (0.0, 1.0, 0.3),    # SENSI: udito, portata della voce sentita (sotto 0.1 è sordo)
    "smell":         (0.0, 1.0, 0.5),    # SENSI: olfatto fine (chemiotassi); sotto 0.1 sente solo il profumo lontano
    "protease":      (0.0, 1.0, 0.25),   # CIBI: enzima per digerire le proteine
    "lipase":        (0.0, 1.0, 0.1),    # CIBI: enzima per digerire i grassi
    "bacteriocin":   (0.0, 1.0, 0.15),   # COLONIE: batteriocine, veleni che colpiscono solo le colonie rivali
    "pilus":         (0.0, 1.0, 0.3),    # COLONIE: pilo sessuale, voglia di incrociarsi (coniugazione) con altre colonie
    "swim":          (0.0, 1.0, 0.05),   # FIUMI: capacità di nuotare controcorrente senza annegare
    "hunter":        (0.0, 1.0, 0.05),   # PREDATORI ESTERNI: vegetariani che cacciano i protozoi (tipo Bdellovibrio)
    "aerobic":       (0.0, 1.0, 0.5),    # BIOLOGIA: 1 = respira ossigeno (rende di più), 0 = fermenta (vive senza ossigeno)
    "photo":         (0.0, 1.0, 0.03),   # BIOLOGIA: fotosintesi (energia dalla luce del giorno, come i cianobatteri)
    "siderophore":   (0.0, 1.0, 0.3),    # BIOLOGIA: siderofori, molecole che catturano il ferro (bene pubblico)
    "mutator":       (0.0, 1.0, 0.05),   # BIOLOGIA: ceppo mutatore (corregge male il DNA: figli più diversi)
    "pigment":       (0.0, 1.0, 0.1),    # BIOLOGIA: pigmenti che proteggono dai raggi UV di mezzogiorno
    "magneto":       (0.0, 1.0, 0.05),   # BIOLOGIA: magnetosomi, bussola interna per viaggiare dritto
    "gram":          (0.0, 1.0, 0.3),    # NATURA: parete (0 = Gram-negativo, 1 = Gram-positivo)
    "capsule":       (0.0, 1.0, 0.15),   # NATURA: capsula viscida (protegge, ma pesa)
    "t6ss":          (0.0, 1.0, 0.1),    # NATURA: siringa molecolare contro le colonie nemiche
    "nfix":          (0.0, 1.0, 0.1),    # NATURA: azotofissatore
    "osmo":          (0.0, 1.0, 0.2),    # NATURA: osmoprotettori contro il sale
    "sulfur":        (0.0, 1.0, 0.05),   # NATURA: chemiolitotrofo (mangia lo zolfo della sorgente calda)
    "quench":        (0.0, 1.0, 0.05),   # NATURA: spegne i segnali di quorum delle altre colonie
}
MUTATION_RATE = 0.15      # probabilità che ciascun gene muti alla nascita
MUTATION_STRENGTH = 0.08  # ampiezza della mutazione (frazione dell'intervallo del gene)
BRAIN_MUTATION_RATE = 0.10
BRAIN_MUTATION_STRENGTH = 0.25
# Trade-off: geni "costosi" aumentano il metabolismo
SPEED_TRAIT_COST = 0.004      # costo extra per unità di max_speed
EFFICIENCY_TRAIT_COST = 0.010 # costo extra per unità di efficienza

# --- Carnivori (batteri che mangiano altri batteri) -------------------------
# Una mutazione rara può trasformare un vegetariano in carnivoro. È molto più
# probabile quando la madre si divide in una zona povera di cibo (stress da fame:
# i batteri affamati mutano di più, come nella risposta SOS reale).
CARNIVORE_MUTATION_BASE = 0.0005  # probabilità per figlia in condizioni normali
CARNIVORE_MUTATION_STRESS = 0.03  # probabilità per figlia quando il cibo scarseggia
STARVATION_FOOD = 0.15            # sotto questo nutriente nella cella = "carestia"
CARNIVORE_REVERT = 0.002          # probabilità che un carnivoro torni vegetariano
CARNIVORE_LIFESPAN_FACTOR = 5.0  # i carnivori vivono 5 volte più a lungo (età massima del gene × 5)
CARNIVORE_SPEED_FACTOR = 0.85     # i carnivori sono più lenti: 85% della loro velocità genetica (prima 75%)
CARNIVORE_METABOLISM = 0.1        # metabolismo più basso del 90%: consumano il 10% di un vegetariano
CARNIVORE_PLANT_FACTOR = 0.0      # i carnivori NON mangiano i nutrienti: solo prede
PREY_SIZE_RATIO = 1.4             # da solo inghiotte prede fino a 1.4 volte il suo raggio (prima 1.2)
PREDATION_EFFICIENCY = 0.9        # frazione dell'energia della preda che ottiene (prima 0.8)
CATCH_REACH = 1.3                 # BALZO: cattura una preda già a 1.3 volte la distanza di contatto
PREY_BIOMASS = 4.0                # energia extra per unità di raggio² della preda
CARNIVORE_DIGEST = 40             # tick di digestione dopo un pasto (non può cacciare; prima 60)
SCENT_CELL = 40                   # griglia per "fiutare" prede e carnivori a distanza
# Specializzazione: gene "dieta" (0 = predatore puro, 1 = saprofago puro)
SCAVENGE_RATE = 0.8       # energia che un carnivoro stacca da un cadavere per tick, per unità di raggio
DIET_MIN_SKILL = 0.1      # resa minima (con la specializzazione opposta) di prede o cadaveri
DIET_EXPONENT = 2.0       # >1: conviene specializzarsi (un "tuttofare" a metà rende poco in entrambi)
DIET_SPLIT = 0.5          # dieta < 0.5 = predatore, >= 0.5 = saprofago (solo per conteggi e colori)
# Cannibali: carnivori che mangiano anche altri carnivori
CANNIBAL_MUTATION_BASE = 0.001    # probabilità per figlia di un carnivoro in condizioni normali
CANNIBAL_MUTATION_STRESS = 0.05   # probabilità quando i carnivori sono in difficoltà (poche prede intorno)
CANNIBAL_PREY_SCARCE = 0.05       # sotto questo "odore di prede" i carnivori sono in difficoltà
CANNIBAL_REVERT = 0.01            # probabilità che un cannibale torni carnivoro normale
# Intelligenza di branco (richiamo dei carnivori)
CALL_HOPS = 2             # il richiamo sulla preda viene ripetuto fino a 2 volte di compagno in compagno
COMM_RADIUS = 130                 # raggio entro cui i carnivori si scambiano informazioni
PACK_RADIUS = 40                  # alleati entro questa distanza contano come "branco"
PACK_SIZE_BONUS = 0.35            # ogni alleato vicino permette prede più grandi (+35% raggio)
PACK_SHARE = 0.4                  # frazione del pasto divisa con i carnivori in contatto radio

# --- Vista ----------------------------------------------------------------------
VEG_VIEW = 30             # i vegetariani vedono i carnivori solo entro 30 px (vista scarsa)
CARN_VIEW = 100           # i carnivori vedono prede, compagni e cadaveri entro 100 px (vista buona)

# --- Allarme dei vegetariani -----------------------------------------------------
ALARM_RADIUS = 2 * COMM_RADIUS  # raggio dell'allarme: il DOPPIO del richiamo dei carnivori (COMM_RADIUS)
ALARM_HOPS = CALL_HOPS     # l'allarme viene ripetuto fino a 2 volte (come il richiamo): portata totale doppia
ALARM_RELAY = 0.8         # chi ripete l'allarme lo trasmette all'80% della forza
ALARM_FADE = 0.93         # senza nuove notizie l'allarme si affievolisce del 7% per tick
ALARM_MIN = 0.2           # sotto questa forza l'allarme non viene più ripetuto

# --- Acqua --------------------------------------------------------------------------
# Pozze d'acqua vicino alle oasi. Ogni batterio ha una riserva d'acqua che cala
# a ogni tick; nelle pozze beve. Senz'acqua perde energia e muore di sete.
PONDS_PER_CLUSTER = 6     # pozze d'acqua per ogni zona di oasi
POND_RADIUS = (150, 350)  # raggio di una pozza (min, max)
WATER_LOSS = 0.0002       # acqua persa per tick (una riserva piena dura 5000 tick)
WATER_DRINK = 0.05        # acqua bevuta per tick dentro una pozza (o sulla riva)
WATER_SHORE = 40          # si può bere anche dalla riva, entro questa distanza dall'acqua
WATER_FULL = 0.95         # chi ha cominciato a bere continua fino a questa riserva
WATER_SEEK = 0.35         # sotto questa riserva un vegetariano va a cercare l'acqua
WATER_URGENT = 0.2        # sotto questa anche un carnivoro lascia la caccia per bere
THIRST_DAMAGE = 0.4       # energia persa per tick quando l'acqua è finita

# --- Cervello (AI) ------------------------------------------------------------
# Piccola rete neurale: ingressi -> strato nascosto -> uscite (rotazione, spinta)
BRAIN_HIDDEN = 6          # neuroni nascosti attivi alla nascita dei fondatori
BRAIN_MAX_HIDDEN = 10     # massimo di neuroni nascosti (il cervello può crescere)

# --- Grafico popolazione ------------------------------------------------------
HISTORY_LEN = 260         # punti nel grafico storico
HISTORY_EVERY = 15        # un punto ogni N tick

# --- LETARGO dei vegetariani ------------------------------------------------
# Un vegetariano rimasto senza energia non muore di fame: si ferma in letargo.
# Se resta immobile per DORMANCY_TICKS tick si ricarica e riparte. Nel letargo
# non consuma né energia né acqua, ma può essere mangiato e invecchia.
DORMANCY_TICKS = 1000
DORMANCY_WAKE_ENERGY = 0.25   # energia al risveglio (frazione dell'energia massima)
# Risveglio per il cibo: un batterio in letargo che vede del cibo vicino si
# riprende subito, con un po' di energia, per andare a mangiare
DORMANCY_FOOD_WAKE = 0.3      # cibo minimo (in una cella) che lo fa risvegliare
DORMANCY_FOOD_ENERGY = 0.15   # energia con cui si risveglia (sopra la soglia di sfinimento del 10%)
DORMANCY_LOOK_EVERY = 10      # ogni quanti tick di letargo si guarda intorno
DORMANCY_LOOK_MIN = 20        # tick minimi di letargo prima di guardarsi intorno


# =============================================================================
# AMBIENTE REALISTICO (le 10 idee): campi a grana grossa su tutto il campo
# =============================================================================
# --- Ambiente realistico ---------------------------------------------------
ENV_CELL = 200            # lato di una cella dei campi ambientali (px): 150×100 celle
ENV_UPDATE_EVERY = 5      # i campi si aggiornano ogni 5 tick

# 1) CHEMIOTASSI: i nutrienti si diffondono e formano gradienti
CHEMO_DIFFUSION = 4       # passi di diffusione a ogni aggiornamento
CHEMO_PROBE = 250         # distanza a cui il batterio confronta la concentrazione
CHEMO_WEIGHT = 0.4        # peso del gradiente diffuso nei sensi del cibo
CHEMO_SCALE = 0.3         # differenza di concentrazione che dà il segnale massimo (le briciole contano poco)

# 2) QUORUM SENSING: molecole segnale rilasciate da ogni vegetariano
QUORUM_THRESHOLD = 5.0    # segnale (≈ vegetariani per cella di 200 px, diffuso) oltre cui scatta il quorum

# 3) BIOFILM
BIOFILM_TICKS = 80        # tick di quorum quasi fermo per formare il biofilm
BIOFILM_SPEED = 0.3       # nel biofilm la velocità scende al 30%
BIOFILM_PROTECTION = 0.35 # probabilità che un attacco di un carnivoro fallisca
BIOFILM_SHIELD = 0.5      # tossine e fagi colpiscono al 50%
BIOFILM_FOOD = 0.2        # nutriente diffuso minimo: senza cibo il biofilm si dissolve
BIOFILM_COST = 0.01       # energia per tick per produrre la matrice del biofilm

# 4) SPORE
SPORE_FOOD = 0.05         # in letargo, se il nutriente diffuso è sotto questo valore può sporulare
SPORE_WAKE_FOOD = 0.15    # la spora germina quando il nutriente diffuso torna sopra questo
SPORE_DRIFT = 0.4         # le spore sono trasportate a caso (px per tick)
SPORE_LIFE = 20000        # dopo questi tick la spora muore
SPORE_EDIBLE = True       # i carnivori mangiano anche le spore (letargo profondo), non solo i batteri in letargo

# 5) TRASFERIMENTO GENICO ORIZZONTALE
HGT_RATE = 0.002          # probabilità per tick di contatto di ricevere un gene dal vicino

# 6) TOSSINE E RESISTENZA
TOXIN_EMIT = 1.0          # tossina rilasciata per tick = gene tossina × raggio² × questo / 100
TOXIN_DECAY = 0.85        # la tossina si degrada (fattore per aggiornamento)
TOXIN_DAMAGE = 0.004      # energia persa per tick per unità di tossina
TOXIN_COST = 0.08         # costo per tick di produrre tossine (× gene)
RESISTANCE_COST = 0.04    # costo per tick della resistenza (× gene)

# 7) TEMPERATURA E pH (campi fissi, generati a ogni partita)
ENV_BLOBS = 14            # zone calde/fredde e acide/basiche
ENV_STRESS_COST = 0.6     # costo per tick = questo × (scarto temperatura² + scarto pH²)

# 8) RIFIUTI METABOLICI
WASTE_PER_FOOD = 0.5      # rifiuti prodotti per unità di cibo mangiato
WASTE_DECAY = 0.995       # i rifiuti si smaltiscono lentamente (per aggiornamento)
WASTE_DAMAGE = 0.0008     # energia persa per tick per unità di rifiuti
WASTE_ACID = 0.0015       # i rifiuti abbassano il pH (acidificano) di questo per unità

# 9) BATTERIOFAGI
PHAGE_INFECT = 0.008      # probabilità d'infezione per fago nella cella, per aggiornamento
PHAGE_LATENCY = 300       # tick tra infezione ed esplosione del batterio
PHAGE_BURST = 25          # fagi liberati quando il batterio esplode
PHAGE_DECAY = 0.96        # i fagi liberi si degradano (per aggiornamento)
PHAGE_OUTBREAK_EVERY = 3000   # ogni tanto arriva un'epidemia nella zona più affollata
PHAGE_SEED = 40           # fagi dell'epidemia
PHAGE_RES_COST = 0.04     # costo per tick della resistenza ai fagi (× gene)

# 10) ALBERO GENEALOGICO E SPECIE
SPECIES_DISTANCE = 0.22   # distanza genetica dal fondatore oltre cui nasce una nuova specie


# =============================================================================
# INTELLIGENZA (le 10 idee sull'intelligenza)
# =============================================================================
# --- Intelligenza ----------------------------------------------------------
# 1) MEMORIA A BREVE TERMINE: il cervello rivede due suoi neuroni del tick prima
#    e sente se il cibo sta aumentando o diminuendo (confronto nel tempo)
FOOD_TREND_SCALE = 10.0   # amplificazione del senso "cibo_trend"

# 2) MAPPA MENTALE: ogni batterio ricorda il posto migliore dove ha mangiato e
#    l'ultima pozza dove ha bevuto
MEMORY_FOOD_MIN = 0.4     # cibo minimo perché un posto venga ricordato
MEMORY_FADE = 4000        # dopo tanti tick il ricordo del cibo svanisce
MEMORY_REACH = 80         # arrivato a questa distanza dal ricordo, controlla se c'è ancora cibo

# 3) APPRENDIMENTO IN VITA (rinforzo): il cervello prova piccole variazioni e
#    rafforza quelle che hanno fatto guadagnare energia
LEARN_NOISE = 0.15        # ampiezza delle prove (rumore sulle uscite)
LEARN_RATE = 0.02         # velocità di apprendimento
LEARN_EVERY = 10          # ogni quanti tick si valuta la ricompensa

# 4) CERVELLO CHE EVOLVE LA FORMA (stile NEAT)
ADD_CONN_RATE = 0.05      # probabilità alla nascita di aggiungere una connessione
DEL_CONN_RATE = 0.05      # ...di toglierne una
ADD_NEURON_RATE = 0.02    # ...di aggiungere un neurone nascosto
DEL_NEURON_RATE = 0.02    # ...di toglierne uno (i 4 neuroni dell'istinto sono protetti)
BRAIN_CONN_COST = 0.0004  # costo per tick di ogni connessione attiva

# 5) IMITAZIONE: i giovani copiano parte del cervello del vicino più in forma
IMITATE_AGE = 300         # fino a questa età un batterio è "giovane"
IMITATE_RATE = 0.15       # quanto si avvicina al cervello del modello a ogni imitazione
IMITATE_CHANCE = 0.2      # probabilità di imitare a ogni aggiornamento dell'ambiente

# 6) RUOLI NEL BRANCO: inseguitori e aggiratori
FLANK_LEAD = 25           # l'aggiratore mira dove la preda sarà tra questi tick
FLANK_OFFSET = 40         # e un po' di lato, per chiuderle la strada

# 7) VEDETTE
SENTINEL_VIEW = 50        # una vedetta vede i carnivori fino a questa distanza (gli altri 30)
SENTINEL_EAT = 0.7        # ma mangia al 70% (è distratta dalla guardia)
SENTINEL_CROWD = 4        # con più vicini di così si sposta verso il bordo del gruppo

# 8) MIMETISMO E INGANNO
CAMO_MAX = 0.6            # con mimetismo 1 un carnivoro lo vede solo al 40% della sua vista
CAMO_COST = 0.03          # costo per tick del mimetismo (× gene)
DECEIT_RATE = 0.05        # probabilità per aggiornamento di un falso allarme (× gene), se sul cibo e affollato
DECEIT_FOOD = 0.15        # il bugiardo mente solo se dove si trova c'è almeno questo cibo
DECEIT_TRUST = 0.5        # un falso allarme arriva al 50% della forza di uno vero

# 9) COOPERAZIONE TRA PARENTI
KIN_HUE = 0.04            # stessa specie e colore simile entro questo scarto = parenti
SHARE_GIVER = 0.6         # chi ha più del 60% di energia...
SHARE_TAKER = 0.2         # ...dona a un parente sotto il 20%...
SHARE_AMOUNT = 3.0        # ...questa energia per tick di contatto
KIN_ALARM_BONUS = 0.15    # l'allarme passato tra parenti perde meno forza

# 10) CURIOSITÀ
EXPLORE_TICKS = 300       # durata di un'esplorazione
EXPLORE_CHANCE = 0.01     # probabilità per tick (× gene) di partire, se il cibo è scarso e l'energia basta


# =============================================================================
# STRUMENTI PER OSSERVARE E GIOCARE
# =============================================================================
# --- Strumenti -------------------------------------------------------------
SAVE_DIR = "salvataggi"       # cartella dei salvataggi (tasto K salva, L carica)
EXPORT_DIR = "esportazioni"   # cartella dei file CSV (tasto J)
HISTORY_FULL_LEN = 3000       # punti tenuti per la finestra dei grafici (tasto H)

# Eventi ambientali (tasto V, oppure a caso)
EVENT_CHANCE = 1 / 12000      # probabilità per tick che arrivi un evento a caso
EVENT_TICKS = 1500            # durata di siccità, glaciazione e inondazione
DROUGHT_REGROW = 0.2          # siccità: il cibo ricresce al 20%...
DROUGHT_WATER = 2.0           # ...e si perde acqua al doppio
ICE_AGE_COLD = 0.35           # glaciazione: la temperatura scende di tanto (scala 0-1)
FLOOD_PONDS = 1.8             # inondazione: le pozze si allargano di tanto...
FLOOD_WASH = 0.5              # ...e un'oasi su tre perde metà del cibo
ANTIBIOTIC_RAIN = 3.0         # pioggia di antibiotici: tossina aggiunta ovunque

# Pennelli da "dio" (tasti 0-5, si dipinge con il tasto sinistro)
BRUSH_RADIUS = 120            # raggio del pennello (pixel del campo)
BRUSH_OASIS_RADIUS = 450      # raggio di un'oasi disegnata
BRUSH_POND_RADIUS = 200       # raggio di una pozza disegnata
BRUSH_TOXIN = 2.0             # tossina aggiunta per pennellata

# Esperimenti in regioni isolate (tasto X): muri spessi tanto
REGION_WALL = 3               # celle di 20 px

# Seguire un batterio (tasto I) e diario
DIARY_LEN = 40                # righe di diario tenute per ogni batterio

# Suoni (tasto U accende/spegne)
SOUND_VOLUME = 0.15
SOUND_GAP_MS = 180            # pausa minima tra due suoni dello stesso tipo


# =============================================================================
# AI AVANZATA (le 10 nuove idee sull'intelligenza)
# =============================================================================
# --- AI avanzata -----------------------------------------------------------
# 1) OCCHI VERI: 8 raggi intorno al corpo. Ogni raggio dice quanto è vicina la
#    cosa più vicina in quella direzione e di che tipo è (un numero per tipo)
EYE_RAYS = 8              # numero di raggi (uno ogni 45°)
EYES_EVERY = 2            # gli occhi si aggiornano ogni 2 tick (prestazioni)
EYE_FOOD_MIN = 0.3        # cibo minimo perché un raggio "veda" cibo
EYE_CODE = {              # valore del tipo visto (moltiplicato per la vicinanza 0..1)
    "cibo": 1.0,          # per un carnivoro il "cibo" è una preda
    "acqua": 0.6,
    "compagno": 0.3,
    "muro": -0.5,         # anche il bordo del campo
    "nemico": -1.0,       # un carnivoro (o un cannibale, per un carnivoro)
}

# 2) LINGUAGGIO CHE EVOLVE: un'uscita "voce" libera, che i vicini sentono.
#    Il significato non è deciso da noi: lo trova l'evoluzione
VOICE_RADIUS = 50         # si sentono le voci entro questa distanza (stessa dieta)
VOICE_COST = 0.004        # costo per tick di parlare (× |voce|)
VOICE_MIN = 0.15          # sotto questo volume la voce è silenzio

# 3) PREVEDERE IL FUTURO: il cervello prevede i sensi del tick dopo; l'errore
#    è la SORPRESA, che diventa ricompensa (curiosità intrinseca)
PREDICT_RATE = 0.05       # velocità con cui impara a prevedere
SURPRISE_SMOOTH = 0.1     # quanto in fretta cambia il livello di sorpresa
SURPRISE_REWARD = 0.05    # quanto vale la sorpresa come ricompensa nell'apprendimento
SURPRISE_SCALE = 4.0      # amplificazione del senso "sorpresa"
BORED = 0.02              # sotto questa sorpresa, con poco cibo, si annoia e parte a esplorare

# 4) PIANIFICARE IL VIAGGIO: nel deserto sceglie l'oasi pesando cibo,
#    distanza, energia e acqua per arrivarci, carnivori e affollamento
PLAN_EVERY = 200          # ogni quanti tick rivede il piano
PLAN_DIST0 = 500          # distanza di riferimento (un'oasi a 500 px pesa la metà)
PLAN_DANGER = 0.5         # penalità per ogni carnivoro nell'oasi
PLAN_CROWD = 25           # penalità per l'affollamento (batteri per metà punteggio)
PLAN_POND_NEAR = 900      # un'oasi con una pozza entro questa distanza "ha acqua"
PLAN_SPEED = 0.6          # velocità di crociera stimata (frazione della massima)
PLAN_MARGIN = 1.2         # vuole arrivare con il 20% di scorta

# 5) ORMONI ED EMOZIONI: livelli lenti che cambiano sensi e comportamento
HUNGER_RATE = 0.01        # la fame segue (lentamente) la mancanza di energia
FEAR_DECAY = 0.985        # la paura si spegne piano piano
FEAR_BOOST = 0.3          # adrenalina: con paura 1 va il 30% più veloce
SATIETY_GAIN = 0.4        # la sazietà sale mangiando (× cibo mangiato)
SATIETY_DECAY = 0.99      # e cala piano
SATIETY_SLOW = 0.5        # sazio: la spinta cala fino al 50% (digerisce)
HUNGER_BRAVE = 0.6        # affamato: ignora gli allarmi sentiti più deboli di fame × questo

# 6) SONNO CHE CONSOLIDA: in letargo (e i carnivori mentre digeriscono)
#    rivive i ricordi migliori e peggiori e ne rafforza la lezione
EPISODES = 6              # ricordi tenuti (i più importanti)
EPISODE_MIN = 0.02        # importanza minima (|ricompensa|) per ricordare
SLEEP_REPLAY_EVERY = 25   # ogni quanti tick di sonno rivive un ricordo
SLEEP_GAIN = 0.5          # forza del ripasso rispetto all'esperienza vera

# 7) FIDUCIA E REPUTAZIONE: chi riceve un allarme controlla se era vero
TRUST_CHECK = 60          # tick per verificare un allarme ricevuto
TRUST_UP = 0.1            # allarme confermato: la fiducia sale
TRUST_DOWN = 0.3          # allarme falso: la fiducia scende
TRUST_IGNORE = 0.3        # sotto questa fiducia l'allarme di quel compagno non si ascolta
TRUST_MEMORY = 20         # compagni ricordati

# 8) FALCHI E COLOMBE: il cibo conteso
CONTEST_FOOD = 0.3        # si litiga solo dove c'è almeno questo cibo
FIGHT_COST = 2.0          # energia persa da due falchi che lottano
YIELD_TICKS = 40          # chi cede si allontana e non mangia per questi tick
CONTEST_EVERY = 10        # la stessa coppia litiga al massimo una volta ogni 10 tick

# 9) FINTA MORTE E TRAPPOLE
FEIGN_DIST = 25           # si finge morto se un carnivoro è più vicino di così...
FEIGN_CHANCE = 0.05       # ...con questa probabilità per tick (× gene)
FEIGN_TICKS = 120         # durata della finta morte
FEIGN_FOOL = 0.85         # un predatore (non un saprofago) ci casca con questa probabilità
TRAP_POND_DIST = 250      # una cattura entro questa distanza da una pozza insegna il posto
TRAP_WAIT = 60            # l'aspettatore si apposta entro questa distanza dalla pozza
TRAP_HIDE = 0.5           # appostato e fermo, i vegetariani lo vedono solo a metà distanza
TRAP_FADE = 5000          # dopo tanti tick senza catture la trappola si dimentica

# 10) ALLEVAMENTO E ARENA
BREED_REWARD = 0.5        # premio (tasto 6 + click): energia = metà del massimo, si divide prima
BREED_PUNISH = 0.6        # punizione (tasto 7 + click): perde il 60% dell'energia
CHAMPION_DIR = "campioni" # cartella dei cervelli salvati (tasto O)
ARENA_COPIES = 8          # copie di ogni campione nell'arena
ARENA_TICKS = 1500        # durata della gara nell'arena (tasto P)


# =============================================================================
# AI ANCORA PIÙ INTELLIGENTE (le altre 10 idee)
# =============================================================================
# --- AI di gruppo e cultura --------------------------------------------------
# 1) CERVELLO RICORRENTE: 2 celle di memoria con una "porta" (come le LSTM):
#    la porta decide quanto tenere del passato e quanto scrivere di nuovo
MEM_CELLS = 2             # celle di memoria a lungo termine

# 2) ATTENZIONE sugli 8 occhi: pesi evoluti + quello che spicca di più
ATTENTION_SALIENCE = 2.0  # quanto attira l'attenzione una cosa vicina o importante
ATTENTION_MIN = 0.25      # anche un raggio ignorato conserva il 25% del segnale

# 3) MODELLO DEGLI ALTRI: si prevede dove sarà l'altro e si mira lì
FORESIGHT_MAX = 1.5       # con gene 1 anticipa del 150% del tempo per raggiungerlo
FORESIGHT_TICKS = 60      # anticipo massimo (tick)

# 4) CULTURA: quello che si impara in vita (non i geni) passa a figli e vicini
CULTURE_KEEP = 0.8        # le figlie ricevono l'80% di quello che la madre ha imparato
TEACH_CHANCE = 0.1        # probabilità (per aggiornamento) che un adulto insegni a un giovane vicino
TEACH_RATE = 0.3          # quanto del sapere del maestro passa all'allievo
TEACH_AGE = 600           # sopra questa età si può insegnare
PLACE_SHARE = 0.2         # probabilità di raccontare a un vicino dove c'è cibo (tradizione dei posti)

# 5) SPECIALIZZAZIONE NEL BIOFILM
FORAGER_EAT = 1.3         # il raccoglitore mangia il 30% in più...
FORAGER_GIVE = 1.5        # ...e dona questa energia per tick al riproduttore che tocca
BREEDER_EAT = 0.8         # il riproduttore mangia meno...
BREEDER_COOLDOWN = 2      # ...ma il tempo tra due divisioni passa al doppio della velocità
DEFENDER_SHIELD = 0.12    # ogni difensore vicino aumenta la protezione del biofilm di tanto
DEFENDER_COST = 0.02      # costo per tick del difensore
DEFENDER_MAX = 0.8        # protezione massima

# 6) COSTRUZIONE
BUILD_WALL_TICKS = 600    # durata di un muro di matrice
BUILD_COST = 3.0          # energia per costruire un pezzo di muro
BUILD_DIST = 25           # il muro si mette a questa distanza, verso il carnivoro
FARM_COST = 4.0           # energia per seminare un orto
FARM_TICKS = 2000         # durata di un orto
FARM_GROW = 0.004         # nutriente che l'orto fa crescere per tick nella sua cella
FARM_MAX = 0.6            # fino a questo livello
FARM_ENERGY = 0.7         # semina solo chi ha più del 70% di energia
FARM_FOOD = 0.1           # e solo dove il cibo è sotto questo livello (ma vicino a un'oasi)
FARM_LIMIT = 400          # orti al massimo nel campo
FARM_NEAR = 0.05          # semina solo dove arriva un po' di nutriente diffuso (vicino a un'oasi)
BUILD_CHANCE = 0.05       # probabilità per aggiornamento che un costruttore costruisca

# 7) SCAMBIO E ALLEANZE
TRADE_PRICE = 4.0         # energia pagata per sapere dove c'è cibo
TRADE_HUNGER = 0.5        # compra solo chi ha almeno questa fame
ALLY_MAX = 8              # alleati ricordati
ALLY_ALARM_BONUS = 0.2    # l'allarme di un alleato arriva più forte

# 8) EVOLUZIONE DEI SENSI
SENSE_MIN = 0.1           # sotto questo valore del gene il senso non esiste (e non costa)
EYESIGHT_COST = 0.02      # costo per tick degli occhi (× gene)
HEARING_COST = 0.01       # costo per tick dell'udito (× gene)
SMELL_COST = 0.01         # costo per tick dell'olfatto fine (× gene)

# 9) GIOCO E ALLENAMENTO
PLAY_AGE = 400            # fino a questa età un giovane gioca, se un adulto parente è vicino
PLAY_NOISE = 2.5          # giocando prova variazioni 2.5 volte più grandi
PLAY_COST = 0.5           # giocando consuma la metà (è al sicuro vicino ai genitori)
PLAY_RADIUS = 40          # distanza massima dall'adulto parente (i vicini dopo un urto)

# 10) INDICE DI INTELLIGENZA
IQ_EVERY = 500            # ogni quanti tick si misura l'intelligenza della colonia


# =============================================================================
# SIMULATORE REALISTICO (lavoro della notte)
# =============================================================================
# --- Tipi di cibo ---------------------------------------------------------------
# Ogni oasi ha un tipo di cibo. Zuccheri: li digeriscono tutti. Proteine e
# grassi rendono di più ma servono gli enzimi (geni protease e lipase).
FOOD_KINDS = ("zuccheri", "proteine", "grassi")
FOOD_KIND_ENERGY = (1.0, 1.6, 2.4)    # energia di un'unità di cibo di quel tipo (× FOOD_TO_ENERGY)
FOOD_KIND_SHARE = (0.55, 0.30, 0.15)  # frequenza dei tipi nelle oasi nuove
FOOD_KIND_COLOR = ((95, 215, 90), (235, 140, 70), (240, 220, 90))   # verde, arancio, giallo
DIGEST_MIN = 0.1          # senza enzima si digerisce comunque il 10% di proteine e grassi
ENZYME_COST = 0.012       # costo per tick di ogni enzima (× gene)
TASTE_LEARN = 0.05        # RICERCA DEL CIBO MIGLIORE: velocità con cui impara quanto rende ogni tipo
TASTE_MIN = 0.2           # anche il cibo meno gradito pesa almeno il 20%

# --- Colonie ---------------------------------------------------------------------
# Più colonie fondate in zone diverse. Ogni colonia ha un colore, una specialità
# e rapporti con le altre: rivali (normale), alleate o in guerra.
COLONIES_START = 5        # colonie all'inizio (3 nella zona centrale, 2 in un'altra zona)
COLONIES_MAX = 12         # numero massimo di colonie vive (le colonie ibride nascono finché c'è posto)
COLONY_PER_CLUSTER = 3    # colonie che nascono nella stessa zona fertile (vicine e rivali)
COLONY_HOME_DIST = 1100   # distanza della casa di ogni colonia dal centro della zona
COLONY_HOME_ANGLES = (0, 120, 200)   # posizione delle case intorno al centro (gradi)
COLONY_FOUNDERS = 10      # batteri fondatori di ogni colonia
COLONY_EVERY = 200        # ogni quanti tick si aggiornano rapporti, alleanze e specialità
COLONY_NAMES = ("Aurora", "Borea", "Cobalto", "Duna", "Ebano", "Fiordo", "Giada", "Indaco",
                "Lapis", "Marea", "Nebbia", "Opale", "Prisma", "Quarzo", "Rugiada", "Selva",
                "Tundra", "Vento", "Zefiro", "Ambra")
# SPECIALITÀ: ogni colonia fondatrice parte con un gene più alto (+ questo)
SPECIALTY_BOOST = 0.45   # (frazione dell'intervallo del gene)
SPECIALTIES_ALWAYS = ("cacciatrice", "nuotatrice", "guerriera")   # specialità sempre presenti all'inizio
SPECIALTIES = {           # nome della specialità -> gene che la definisce
    "raccoglitrice": "efficiency",
    "guerriera": "bacteriocin",
    "costruttrice": "builder",
    "esploratrice": "curiosity",
    "buongustaia": "lipase",
    "nuotatrice": "swim",
    "cacciatrice": "hunter",
    "corazzata": "resistance",
}
# BATTERIOCINE: veleni specifici di colonia (chi li produce e i compagni sono immuni)
BACTERIOCIN_EMIT = 1.0    # rilascio per tick = gene × raggio² × questo / 100
BACTERIOCIN_DECAY = 0.8   # si degradano (fattore per aggiornamento dei campi)
BACTERIOCIN_DAMAGE = 0.005  # energia persa per tick per unità di batteriocina nemica
BACTERIOCIN_COST = 0.05   # costo per tick di produrle (× gene)
WAR_BOOST = 1.6           # in guerra (o contro il nemico comune) se ne producono di più
# ALLEANZE: quando una colonia diventa troppo forte, le altre vicine si alleano contro di lei
ALLIANCE_THREAT = 1.5     # la più grande è una minaccia se ha 1.5 volte la popolazione della seconda
ALLIANCE_RANGE = 9000     # si alleano le colonie con il centro entro questa distanza dalla minaccia
ALLIANCE_END = 1.15       # l'alleanza si scioglie quando la minaccia scende sotto 1.15 volte la seconda
HOSTILITY_DECAY = 0.9     # il rancore tra colonie si dimentica piano (per aggiornamento)
WAR_HOSTILITY = 30.0      # sopra questo rancore due colonie sono in guerra
# INCROCI (coniugazione tra colonie diverse) -> nuove specie
CONJ_RATE = 0.05          # probabilità per tick di contatto (× pilo di entrambi)
CONJ_ALLY = 2.0           # tra colonie alleate gli incroci sono 2 volte più facili
HYBRID_COLONY_CHANCE = 0.35  # probabilità che un ibrido fondi una colonia nuova (se c'è posto)
HYBRID_GRACE = 1500       # per questi tick la colonia ibrida è alleata delle due colonie madri
COLONY_MIN_ALIVE = 3      # sotto questi membri una colonia non conta per le alleanze

# --- Fiumi ------------------------------------------------------------------------
# Corsi d'acqua che attraversano tutto il campo e separano le colonie. Nell'acqua
# la corrente trascina e chi non sa nuotare (gene swim basso) si sfinisce e annega.
RIVERS = 2                # fiumi: ognuno separa le prime due colonie di una zona
RIVER_WIDTH = 160         # larghezza del fiume (pixel)
RIVER_MEANDER = 900       # ampiezza delle anse
RIVER_FLOW = 0.6          # velocità della corrente (pixel per tick) per chi non nuota
RIVER_COST = 1.6          # energia persa per tick in acqua da chi non sa nuotare (× (1 − nuoto/SWIM_FULL)²)
SWIM_FULL = 0.8           # con nuoto effettivo da qui in su in acqua non si fatica più
SWIM_COST = 0.02          # costo per tick dei flagelli da nuotatore (× gene swim)
SWIM_SAFE = 0.5           # sopra questo gene il fiume non fa paura (gli occhi lo vedono come acqua, non come muro)
RIVER_LEARN = 0.5         # IMPARARE A NUOTARE: nuoto effettivo = gene swim + questo × abilità imparata
RIVER_SKILL_GAIN = 0.35   # abilità guadagnata a ogni attraversamento riuscito (massimo 1)
RIVER_LOOK_EVERY = 25     # ogni quanti tick un nuotatore guarda se c'è un fiume vicino
RIVER_LOOK = 220          # ...entro questa distanza
RIVER_VENTURE = 0.3       # probabilità di partire per attraversarlo
RIVER_VENTURE_ENERGY = 0.8    # solo se ha almeno l'80% di energia
RIVER_VENTURE_TICKS = 350     # e nuota dritto per questi tick
RIVER_VENTURE_THRUST = 0.7    # spinta minima durante la traversata
RIVER_VENTURE_AFTER = 40      # tick di rotta ancora dopo essere arrivato sull'altra riva
RIVER_PLAN_PENALTY = 0.05 # chi non sa nuotare non pianifica viaggi oltre il fiume (punteggio × questo)

# --- Predatori esterni (protozoi) --------------------------------------------------
# Amebe grandi che arrivano dall'esterno e inghiottono i batteri (fagocitosi).
# Il biofilm le ostacola; i batteri con il gene "hunter" alto le combattono:
# le avvelenano a contatto e, se inghiottiti, le uccidono da dentro (come Legionella).
PROTO_FIRST = 800         # i primi protozoi arrivano dopo questo tick
PROTO_START = 4           # quanti arrivano la prima volta
PROTO_ARRIVE = 1500       # ogni quanti tick ne arrivano altri, se sono pochi
PROTO_MIN = 3             # se ce ne sono meno di così, ne arrivano PROTO_ARRIVE_N
PROTO_ARRIVE_N = 2
PROTO_ARRIVE_DIST = 600   # arrivano a questa distanza da un batterio
PROTO_GOAL_EVERY = 300    # ogni quanti tick scelgono una nuova zona abitata da raggiungere (fiutandola)
PROTO_MAX = 30            # numero massimo di protozoi
PROTO_RADIUS = (22.0, 40.0)   # raggio da appena nato a pronto a dividersi
PROTO_SPEED = 0.9         # velocità (più lenti dei vegetariani, quanto i carnivori)
PROTO_VIEW = 180          # distanza a cui sente i batteri
PROTO_ENERGY = 300.0      # energia iniziale
PROTO_DIVIDE = 700.0      # energia per dividersi in due
PROTO_METABOLISM = 0.15   # consumo per tick
PROTO_GAIN = 0.6          # frazione dell'energia della preda che ottiene
PROTO_DIGEST = 12         # tick tra un boccone e l'altro
PROTO_LIFE = 12000        # vita massima
PROTO_BIOFILM_SHIELD = 0.8    # probabilità che il biofilm respinga il morso
PROTO_ALARM = 0.9         # forza dell'allarme dato da chi vede un protozoo
PROTO_NUTRIENT = 0.8      # nutrienti liberati per cella (raggio 4 celle) quando un protozoo muore
# CACCIATORI DI PROTOZOI (gene hunter, solo vegetariani)
HUNTER_MIN = 0.5          # sopra questo gene il vegetariano è un cacciatore di protozoi
HUNTER_VIEW = 220         # distanza a cui un cacciatore punta un protozoo
HUNTER_DAMAGE = 6.0       # energia tolta al protozoo per tick di contatto (× gene)
HUNTER_CHASE_TICKS = 10  # il cacciatore che vede un protozoo lo insegue (rinnovato finché lo vede)
HUNTER_SMELL = 2500       # i cacciatori fiutano i protozoi fino a questa distanza e vanno a cercarli
HUNTER_SMELL_EVERY = 20   # ogni quanti tick fiutano
HUNTER_SMELL_ENERGY = 0.4 # solo se hanno almeno il 40% di energia
HUNTER_THRUST = 0.8       # spinta minima dell'inseguimento
HUNTER_GAIN = 0.6         # frazione del danno che il cacciatore guadagna in energia
HUNTER_SURVIVE = 0.9      # probabilità (× gene) di sopravvivere se inghiottito: infetta il protozoo
HUNTER_INFECT_TICKS = 300 # il protozoo infettato muore dopo questi tick e libera nuovi cacciatori
HUNTER_BURST = 3          # cacciatori che escono dal protozoo morto
HUNTER_COST = 0.02        # costo per tick (× gene)

# --- Biologia reale (le migliorie della notte, biology.py) -------------------------
# 1) CICLO CELLULARE
LAG_TICKS = 50            # fase di latenza: una figlia appena nata cresce più piano per questi tick
LAG_GROWTH = 0.7          # ...al 70%
ASYM_SPLIT = 0.06         # divisione asimmetrica: una figlia riceve fino al 6% di energia in più dell'altra
POLE_AGING = 0.04         # polo vecchio: ogni generazione con il polo vecchio accorcia la vita del 4%...
POLE_AGING_MAX = 0.3      # ...fino al 30%
SENESCENCE_START = 0.8    # dopo l'80% della vita il metabolismo cresce (vecchiaia)...
SENESCENCE_COST = 0.5     # ...fino a +50% alla fine
FILAMENT_DAMAGE = 0.15    # sopra questo danno per tick (tossine, batteriocine, UV) la cellula si allunga e non si divide
FILAMENT_TICKS = 150      # durata della filamentazione (risposta SOS)
DIV_WATER_MIN = 0.25      # con meno acqua di così non ci si divide
CONTACT_INHIBIT = 7       # con 7 o più vicini a contatto non ci si divide (manca lo spazio)
COSTLY_GENES = ("toxin", "resistance", "phage_res", "bacteriocin", "hunter", "photo", "siderophore", "pigment")
GENOME_COST = 0.8         # costo della divisione in più per ogni gene "costoso" sopra 0.6 (copiare il DNA costa)
PERSISTER_RATE = 0.01     # cellule persistenti: l'1% delle figlie nasce "addormentata" (scommessa sul futuro)
PERSISTER_TICKS = 400     # una persistente si sveglia dopo questi tick
PERSISTER_METAB = 0.2     # e intanto consuma il 20%; tossine, batteriocine e antibiotici non la toccano
EPIGENETIC = 0.5          # le figlie ereditano metà della paura e della fame della madre
PLASMID_LOSS = 0.02       # senza nemici intorno il gene delle batteriocine (plasmide) cala di tanto a ogni controllo
GROWTH_LAW = 0.08         # legge di crescita: con cibo ricco ci si divide più grandi (fino a +8%)
# 2) METABOLISMO
MONOD_K = 0.25            # cinetica di Monod: si mangia ∝ cibo / (K + cibo)
DIAUXIE_TICKS = 60        # diauxia: cambiando tipo di cibo serve tempo per cambiare enzimi...
DIAUXIE_FACTOR = 0.5      # ...e intanto si digerisce al 50%
CATABOLITE_SAVE = 0.6     # repressione da catabolita: mangiando zuccheri gli altri enzimi costano il 60% in meno
RESERVE_MAX = 0.3         # riserve (glicogeno): fino al 30% dell'energia massima
RESERVE_IN = 0.85         # sopra l'85% di energia il surplus va nelle riserve
RESERVE_OUT = 0.3         # sotto il 30% si usano le riserve
RESERVE_RATE = 0.5        # energia spostata per tick da/verso le riserve
AEROBIC_YIELD = 0.6       # respirazione: resa in più (× gene aerobico × ossigeno)
FERMENT_YIELD = 0.75      # fermentazione: resa base senza ossigeno
O2_DAMAGE = 0.05          # danno per tick agli anaerobi stretti (gene < 0.2) in pieno ossigeno
ACETATE_MAKE = 0.5        # i fermentatori producono acetato (× cibo mangiato)
ACETATE_GAIN = 0.03       # energia per tick dall'acetato (cross-feeding, solo chi respira)
ACETATE_ACID = 0.02       # l'acetato acidifica (pH più basso)
ACETATE_DECAY = 0.9
OVERFLOW_FOOD = 0.85      # metabolismo di trabocco: con cibo oltre l'85% anche chi respira fa un po' di acetato
SHADE = 0.15              # ombra: la luce per la fotosintesi cala con i vicini (÷ (1 + questo × vicini))
PHOTO_GAIN = 0.12         # fotosintesi: energia per tick in piena luce (× gene)
PHOTO_COST = 0.02         # costo dei pigmenti fotosintetici (× gene)
Q10 = 1.5                 # metabolismo e crescita ×1.5 ogni "10 gradi" (0.5 di temperatura nel campo 0..1)
STRINGENT_HUNGER = 0.7    # risposta stringente: con fame sopra 0.7 e poco cibo...
STRINGENT_METAB = 0.8     # ...il metabolismo scende all'80% (ma si cresce meno)
SHRINK_RATE = 0.004       # autofagia: affamato si rimpicciolisce per ricavare energia
SHRINK_ENERGY = 0.6       # ...ricavando questa energia per tick
MAINTENANCE_LOW = 0.08    # sotto l'8% di energia si consuma solo il 60% (modalità risparmio)
MAINTENANCE_METAB = 0.6
IRON_BASE = 0.35          # ferro disponibile medio (limita la crescita)
IRON_MIN_GROWTH = 0.6     # senza ferro si cresce al 60%
IRON_GAIN_SID = 1.5       # i siderofori nella cella moltiplicano il ferro catturato
SIDEROPHORE_COST = 0.02   # costo per tick (× gene): chi non li fa (imbroglione) risparmia
EXOENZYME_SHARE = 0.4     # esoenzimi: fino al 40% della digestione arriva dagli enzimi dei vicini
TEMP_ENZYME = 0.3         # gli enzimi rendono meno lontano dalla temperatura preferita
COLD_SPEED = 0.35         # al freddo (temperatura 0) si nuota il 35% più piano
# 3) OSSIGENO, LUCE, STAGIONI
O2_DIFFUSION = 2          # passi di diffusione dell'ossigeno
O2_SUPPLY = 0.08          # ossigeno che entra dall'aria per aggiornamento
O2_CONSUME = 0.004        # ossigeno consumato per batterio che respira
O2_RIVER = 0.3            # i fiumi ossigenano
O2_PHOTO = 0.01           # i fotosintetici producono ossigeno
DAY_LENGTH = 2400         # durata di un giorno (tick)
NIGHT_DARK = 0.35         # di notte la vista si scurisce fino al 35%
SEASON_LENGTH = 12000     # durata di un anno (4 stagioni)
SEASON_TEMP = 0.15        # escursione della temperatura tra estate e inverno
SEASON_REGROW = 0.35      # il cibo ricresce ±35% tra estate e inverno
POND_SEASON = 0.2         # le pozze si allargano in inverno e si restringono in estate (±20%)
DEW_WATER = 0.002         # rugiada: all'alba un po' d'acqua per tutti
UV_DAMAGE = 0.03          # UV a mezzogiorno: danno per tick (× (1 − pigmento))
UV_MUTATION = 2.0         # e mutazioni più frequenti nelle figlie (× questo, al massimo)
PIGMENT_COST = 0.01
RIVER_COOL = 0.1          # l'acqua dei fiumi è più fresca
# 4) MOVIMENTO
TUMBLE_NOISE = 2.5        # corsa e capriola: quando il cibo cala la direzione cambia 2.5 volte di più
SWARM_SPEED = 1.3         # sciame: con quorum e tanto cibo si nuota il 30% più veloci
SWARM_FOOD = 0.5
MAGNETO_STRAIGHT = 0.8    # magnetotassi: la bussola toglie fino all'80% delle deviazioni casuali
MAGNETO_COST = 0.01
TAXIS_TURN = 0.04         # aerotassi, termotassi e chemorepulsione: spinta di virata per tick
BROWNIAN_SMALL = 0.5      # i batteri piccoli sono sballottati di più (fino a +50%)
EPS_SLOW = 0.75           # nel biofilm di altre colonie si nuota al 75%
FATIGUE_RATE = 0.01       # fatica: lo scatto prolungato stanca...
FATIGUE_RECOVER = 0.005   # ...e si recupera piano
DISPERSAL_CROWD = 5       # figlie nate tra 5 o più vicini partono in direzione opposta alla folla
# 5) SEGNALI
NECROMONE_DECAY = 0.85    # segnali di morte: i cadaveri liberano un odore di pericolo
NECROMONE_AVOID = 0.5     # sopra questo valore i vegetariani si allontanano
NECROMONE_PER_DEATH = 1.0
QUENCH_GENE = "pilus"     # (nessun gene nuovo: chi ha il pilo alto degrada anche i segnali altrui)
# 6) GENETICA
MUTATOR_BOOST = 4.0       # il gene mutatore moltiplica la probabilità di mutazione fino a ×5
LETHAL_MUTATION = 0.15    # con molte mutazioni una figlia su ... può non essere vitale (× mutatore)
HGT_FOREIGN = 0.3         # i geni passano meno tra colonie diverse (ricombinazione difficile)
CRISPR_PROTECT = 0.2      # memoria CRISPR: chi è sopravvissuto a un fago si infetta 5 volte meno (anche le figlie)
TRANSDUCTION = 0.3        # i fagi trasportano geni dall'ospite morto ai nuovi infetti
HYBRID_FAR_PENALTY = 0.15 # ibridi tra genitori molto diversi: metabolismo +15% (incompatibilità)
HYBRID_FAR_DIFF = 0.12    # differenza media dei geni oltre cui i genitori sono "molto diversi"
# 7) STRESS
HEAT_SHOCK = 0.35         # scarto di temperatura oltre cui scatta lo shock termico...
HEAT_SHOCK_METAB = 1.25   # ...che costa il 25% in più ma protegge dalle tossine
HEAT_SHOCK_PROTECT = 0.5
DRY_SPORE = 1.5           # senz'acqua la probabilità di diventare spora aumenta
STARVE_SPORE = 1.5
COLD_DORMANCY = 0.12      # sotto questa temperatura si rallenta tutto (metabolismo ×0.6)
# 8) EVENTI NUOVI (tasto V o a caso)
RAIN_TICKS = 400          # pioggia: tutti bevono e le pozze si allargano...
RAIN_PONDS = 1.3          # ...del 30%
HEATWAVE_TICKS = 1200     # ondata di calore...
HEATWAVE_HOT = 0.2        # ...+0.2 di temperatura
BLOOM_OASES = 4           # fioritura: tante oasi si riempiono di colpo
METAL_RADIUS = 6          # metalli pesanti: zona inquinata (celle di 200 px)...
METAL_TOXIN = 6.0         # ...con questa tossina
# 9) GRUPPO, PREDATORI, AMBIENTE
ALLEE_MIN = 6             # effetto Allee: le colonie con meno membri crescono più piano...
ALLEE_GROWTH = 0.8        # ...all'80%
BIOFILM_WATER = 0.5       # nel biofilm l'acqua si perde la metà (canali d'acqua nella matrice)
BIOFILM_CROWD_SHIELD = 0.03   # ogni vicino nel biofilm protegge un po' di più (fino a ...)
BIOFILM_CROWD_MAX = 0.3
COLICIN_BURST = 8.0       # suicidio altruista: chi produce molte batteriocine morendo ne libera tante
GRAZE_SMALL = 7.0         # i protozoi preferiscono le prede piccole (raggio di riferimento)
FILAMENT_GRAZE = 0.7      # un filamento è troppo lungo da inghiottire nel 70% dei casi
MICROCOLONY = 5           # con 5 o più vicini...
MICROCOLONY_GRAZE = 0.3   # ...il morso del protozoo fallisce nel 30% dei casi
CYST_ENERGY = 120.0       # un protozoo affamato si chiude in una cisti...
CYST_METAB = 0.2          # ...consuma il 20%, non si muove, e si riapre se sente prede vicine
EGESTION = 0.15           # i protozoi restituiscono un po' di nutrienti per ogni boccone (anello microbico)
PROTO_SATED_SLOW = 0.5    # un protozoo sazio rallenta
FROZEN_DRINK = 0.3        # in pieno inverno le pozze gelano: si beve al 30%
CIRCADIAN_REST = 0.7      # di notte i fotosintetici riposano (metabolismo al 70%)
TRANSPOSON = 0.003        # trasposone: un gene a caso si spegne (va al minimo) in una figlia su ~300
GENE_DUP = 0.003          # duplicazione genica: un gene a caso si rafforza
GENE_DUP_BOOST = 0.15     # ...di questa frazione dell'intervallo

# --- Natura (secondo blocco di migliorie, natura.py) ---------------------------------
# Bdellovibrio: piccoli predatori che entrano nella preda
BDELLO_FIRST = 2000       # i primi arrivano a questo tick
BDELLO_EVERY = 1500       # poi ogni quanti tick controlla se ne servono altri
BDELLO_MIN = 4            # ...se ce ne sono meno di così
BDELLO_ARRIVE = 8         # quanti ne arrivano
BDELLO_ARRIVE_DIST = 300  # a che distanza da un batterio a caso
BDELLO_SPEED = 2.6        # velocità (molto più veloci dei batteri)
BDELLO_VIEW = 120         # distanza a cui sentono le prede
BDELLO_LIFE = 700         # tick di vita senza preda
BDELLO_TICKS = 180        # tick dentro la preda prima di farla esplodere
BDELLO_BURST = 4          # nuovi Bdellovibrio che escono
BDELLO_MAX = 120          # al massimo
GRAM_POSITIVE = 0.5       # gene gram sopra questo: Gram-positivo, immune al Bdellovibrio
# parete e capsula
GRAM_DRY = 0.3            # un Gram-positivo perde fino al 30% d'acqua in meno
GRAM_BACT = 0.5           # le batteriocine colpiscono i Gram-positivi fino al 50% in meno
GRAM_COST = 0.006         # costo per tick della parete spessa (× gene)
ANTIBIOTIC_GRAM = 0.02    # danno extra per tick durante la pioggia di antibiotici (× gene gram)
CAPSULE_GRAZE = 0.5       # probabilità (× gene) che il morso di un protozoo scivoli via
CAPSULE_PHAGE = 0.5       # infezioni da fago in meno (× gene)
CAPSULE_DRY = 0.3         # acqua persa in meno (× gene)
CAPSULE_BDELLO = 0.6      # probabilità (× gene) di respingere il Bdellovibrio
CAPSULE_SLOW = 0.15       # velocità in meno (× gene)
CAPSULE_COST = 0.008      # costo per tick (× gene)
# siringa molecolare (T6SS)
T6SS_FIRE = 0.2           # probabilità di colpo per tick di contatto (× gene)
T6SS_DAMAGE = 1.5         # energia tolta al nemico
T6SS_COST = 0.01          # costo per tick (× gene)
# fagi temperati
LYSOGENY = 0.3            # probabilità che un fago diventi profago invece di uccidere
PROPHAGE_INDUCE = 0.004   # probabilità per tick di risveglio sotto stress (SOS, UV)
PROPHAGE_SPONT = 0.00003  # probabilità per tick di risveglio spontaneo
LYSO_BONUS = 0.05         # conversione lisogenica: resa del cibo +5%
ABI_CHANCE = 0.3          # suicidio altruista: probabilità (× gene phage_res) quando è infettato
LYSIS_FOOD = 1.5          # cibo liberato da una cellula che esplode
# azoto
N_BASE = 0.7              # azoto medio del terreno (0-1)
N_USE = 0.0004            # consumo per tick per batterio attivo nella cella grande
N_REGEN = 0.0005          # ritorno verso N_BASE per tick
N_FIX = 0.002             # azoto fissato per tick (× gene × assenza di ossigeno)
N_RAIN = 0.05             # azoto portato dalla pioggia (fulmini) a ogni aggiornamento
N_MIN_GROWTH = 0.5        # senza azoto si cresce al 50%
NFIX_COST = 0.02          # la nitrogenasi costa (per tick × gene)
# umidità e sale
MOIST_EVERY = 500         # ogni quanti tick si ricalcola l'umidità (le pozze cambiano)
MOIST_SPREAD = 8          # quanto si allarga l'umidità attorno all'acqua (celle grandi)
MOIST_DECAY = 0.85        # a ogni cella di distanza l'umidità cala così
MOIST_MIN_SPEED = 0.85    # nel secco si nuota all'85%
MOIST_SAVE = 0.3          # sul terreno umido si perde fino al 30% d'acqua in meno
DEW_MOIST = 0.3           # la rugiada inumidisce all'alba
EVAPORATION = 0.5         # col caldo massimo si perde il 50% d'acqua in più
SALINA_SALT = 0.9         # sale al centro della salina
SALINA_RADIUS = 6         # raggio della salina (celle grandi)
POND_SALT = 0.25          # sale sulle rive in piena estate
SALT_DAMAGE = 0.05        # danno per tick per unità di sale sopra il gene osmo
OSMO_COST = 0.005         # costo degli osmoprotettori (× gene)
# temperatura
HOT_SPRING_HEAT = 0.45    # la sorgente calda alza la temperatura di tanto al centro
HOT_SPRING_RADIUS = 4     # raggio (celle grandi)
HOT_SPRING_IRON = 0.5     # ferro in più vicino alla sorgente
ACCLIM_RATE = 0.002       # velocità di acclimatazione per tick
ACCLIM_MAX = 0.15         # quanto si sposta al massimo la temperatura preferita
COLD_SHOCK = 0.25         # calo di temperatura che provoca lo shock
COLD_SHOCK_TICKS = 100
COLD_SHOCK_SPEED = 0.6
# fame
RPOS_HUNGER = 0.8         # fame oltre la quale parte il conto per la fase stazionaria
RPOS_TICKS = 300          # tick di fame per entrare in fase stazionaria
RPOS_PROTECT = 0.6        # in fase stazionaria i danni sono al 60%
RPOS_METAB = 0.8
RPOS_GROWTH = 0.5
SKF_CHANCE = 0.5          # probabilità di cannibalismo (× gene sporulation) invece di andare in letargo
SKF_TAKE = 0.5            # frazione dell'energia della sorella che prende
FLAGELLA_BIOFILM = 0.3    # nel biofilm il costo della velocità è al 30%
# spore
FRUIT_HUNGER = 0.85       # fame per radunarsi in un corpo fruttifero
FRUIT_RANGE = 1500        # solo se il centro della colonia è entro questa distanza
FRUIT_PULL = 0.4          # forza del richiamo verso il centro
FRUIT_MIN = 5             # vicini per essere una spora "del corpo fruttifero"
FRUIT_AGE = 0.5           # le spore del corpo fruttifero invecchiano a metà velocità
WIND_CHANCE = 0.0002      # probabilità per tick che una spora sia portata dal vento
WIND_MIN = 300
WIND_MAX = 2500
# genetica
TA_KILL = 0.1             # chi perde del tutto il plasmide muore con questa probabilità
COMPETENCE_HUNGER = 0.7   # fame oltre la quale si diventa competenti
TRANSFORM_CHANCE = 0.002  # probabilità per tick di prendere DNA
TRANSFORM_RANGE = 80      # da un cadavere entro questa distanza
# protozoi che evolvono
PROTO_MUT = 0.08          # mutazione della velocità e dei gusti alla divisione
# osservazione
NEWS_KEEP = 6             # notizie in diretta mostrate
NEWS_TICKS = 1500         # per quanti tick resta una notizia
# terzo blocco
SULFUR_MAX = 1.0          # zolfo al centro della sorgente calda
SULFUR_GAIN = 0.06        # energia per tick dallo zolfo (× gene × zolfo)
SULFUR_COST = 0.01        # costo degli enzimi dello zolfo (× gene)
CORPSE_N = 0.05           # azoto che torna al terreno da un cadavere decomposto
CORPSE_IRON = 0.02        # ferro che torna al terreno da un cadavere decomposto
PROTO_N = 0.01            # azoto espulso da un protozoo a ogni boccone
KILL_WINNER = 2.0         # i fagi colpiscono di più le specie comuni (× frazione della specie)
TOXIN_DEGRADE = 0.0005    # tossine distrutte per tick per unità di resistenza nella cella (beta-lattamasi)
N_TAXIS = 0.5             # forza della virata verso l'azoto (se è l'azoto a mancare)
SALT_TAXIS = 0.5          # forza della virata lontano dal sale
MOIST_TAXIS = 0.5         # forza della virata verso l'umido (se ha sete)
CAPSULE_PILUS = 0.6       # la capsula ostacola il pilo: incroci e scambi di geni in meno (× gene)
UV_PHAGE = 0.2            # a mezzogiorno gli UV distruggono questa frazione dei fagi liberi
PROTO_TOXIC = 2.0         # i protozoi evitano le prede velenose (punteggio × (1 + questo × gene tossine))
PROTO_COLD_CYST = 0.2     # sotto questa temperatura i protozoi si chiudono in cisti
QUENCH_MIN = 2.0          # spegnitori nella cella oltre i quali le altre colonie perdono il quorum
QUENCH_COST = 0.006       # costo della lattonasi (× gene)
INDUCIBLE_SAVE = 0.4      # senza tossine né fagi intorno la resistenza costa solo il 40% (gene regolato)
NIGHT_COLD = 0.08         # di notte fa più freddo di tanto
DAY_LEN_SEASON = 0.3      # d'estate il giorno è più lungo (luce + questo × stagione)
WIND_SEASON_TURN = 1.2    # a ogni stagione il vento cambia direzione di circa tanto (radianti)
K_WAVE_SAVE = 0.85        # onde di potassio: nel biofilm senza cibo il metabolismo scende all'85%
STRESS_PERSIST = 3.0      # con lo stress nascono più persistenti (× 1 + questo)
GERM_SPREAD = 0.5         # le spore germinano a soglie diverse (± questo)
OMV_DECOY = 0.4           # vescicole esca dei Gram-negativi in gruppo: fagi in meno
PHASE_VAR = 0.003         # variazione di fase: una figlia su ~300 accende o spegne la capsula
RAIN_PULSE = 60           # dopo la pioggia le oasi ricrescono di colpo (unità di cibo per oasi)
RPOS_BACT = 1.0           # in fase stazionaria si producono più batteriocine (× 1 + questo)
