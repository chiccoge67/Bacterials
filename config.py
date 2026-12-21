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
VIEW_W = 1000             # larghezza della vista (finestra sul campo)
VIEW_H = 720              # altezza della vista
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
OASIS_COUNT = 120         # numero di oasi presenti nel campo (costante)
OASIS_RADIUS = (500, 1300) # raggio minimo e massimo di un'oasi (pixel)
OASIS_SPACING = 0.75      # distanza minima tra centri = 0.75 × somma dei raggi (si toccano appena)
OASIS_START_FILL = (0.5, 1.0)  # riempimento iniziale delle oasi (min, max)
FOOD_REGROW_TOTAL = 30.0  # cibo che ricresce in tutto il campo per tick (unità 10×10)
OASIS_MATURE = 0.5        # un'oasi nuova diventa "matura" quando è piena al 50%
OASIS_DEPLETED = 0.1      # un'oasi matura sotto il 10% si secca
OASIS_JUMP = (1500, 4000) # la nuova oasi nasce a questa distanza (min, max) da quella seccata
FOOD_SMELL_CELL = 250     # griglia del "profumo" delle oasi (chemiotassi a lunga distanza)
FOOD_SMELL_RANGE = 600    # oltre questa distanza il profumo di un'oasi si attenua col quadrato
FOOD_CLICK_AMOUNT = 1.0   # cibo aggiunto con il click sinistro
FOOD_CLICK_RADIUS = 5     # raggio (in celle) del cibo aggiunto col click

# --- Popolazione --------------------------------------------------------------
START_BACTERIA = 40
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
REST_RECOVERY = 0.06      # energia recuperata per tick da fermo (riserve interne)...
REST_RECOVERY_CAP = 0.25  # ...ma solo fino al 25% dell'energia massima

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
CORPSE_TICKS = 90         # per quanti tick resta visibile il cadavere (solo grafica)

# --- Movimento ----------------------------------------------------------------
MAX_TURN = 0.25           # rotazione massima per tick (radianti)
MOVE_SCALE = 1.0          # moltiplicatore globale della velocità (frecce SU/GIÙ)
FRICTION = 0.85           # attrito del mezzo (velocità mantenuta per tick)
BODY_SCALE = 1.5          # ingombro di un batterio negli urti = 1.5 × raggio (è un bastoncello)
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
    "hue":           (0.0, 1.0, 0.55),   # colore (solo estetico, utile per vedere le linee genetiche)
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
CARNIVORE_SPEED_FACTOR = 0.75     # i carnivori sono più lenti: 75% della loro velocità genetica
CARNIVORE_METABOLISM = 0.1        # metabolismo più basso del 90%: consumano il 10% di un vegetariano
CARNIVORE_PLANT_FACTOR = 0.11     # quanto bene un carnivoro mangia ancora i nutrienti
PREY_SIZE_RATIO = 1.2             # da solo inghiotte prede fino a 1.2 volte il suo raggio
PREDATION_EFFICIENCY = 0.8        # frazione dell'energia della preda che ottiene
PREY_BIOMASS = 4.0                # energia extra per unità di raggio² della preda
CARNIVORE_DIGEST = 60             # tick di digestione dopo un pasto (non può cacciare)
SCENT_CELL = 40                   # griglia per "fiutare" prede e carnivori a distanza
# Intelligenza di branco
COMM_RADIUS = 130                 # raggio entro cui i carnivori si scambiano informazioni
PACK_RADIUS = 40                  # alleati entro questa distanza contano come "branco"
PACK_SIZE_BONUS = 0.35            # ogni alleato vicino permette prede più grandi (+35% raggio)
PACK_SHARE = 0.4                  # frazione del pasto divisa con i carnivori in contatto radio

# --- Cervello (AI) ------------------------------------------------------------
# Piccola rete neurale: ingressi -> strato nascosto -> uscite (rotazione, spinta)
BRAIN_HIDDEN = 6

# --- Grafico popolazione ------------------------------------------------------
HISTORY_LEN = 260         # punti nel grafico storico
HISTORY_EVERY = 15        # un punto ogni N tick
