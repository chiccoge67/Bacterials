"""
REGOLE DELLA SIMULAZIONE
========================
Tutti i parametri che governano la vita della colonia sono qui, in un solo posto,
così possiamo cambiarli e discuterli senza toccare il resto del codice.

Unità: le distanze sono in pixel, il tempo in "tick" (un passo di simulazione),
l'energia è un numero astratto.
"""

# --- Finestra e mondo ---------------------------------------------------------
WORLD_W = 1000            # larghezza dell'area di coltura (pixel)
WORLD_H = 720             # altezza dell'area di coltura
PANEL_W = 300             # pannello laterale con le statistiche
FPS = 60                  # fotogrammi al secondo della finestra

# --- Cibo (nutrienti nel terreno di coltura) ----------------------------------
FOOD_CELL = 10            # lato di una cella della griglia dei nutrienti
FOOD_MAX = 1.0            # quantità massima di nutriente per cella
FOOD_INITIAL = 0.55       # riempimento iniziale medio
FOOD_REGROW = 0.0012      # ricrescita per tick (logistica: veloce a metà, lenta vicino a 0 e al massimo)
FOOD_SEED = 0.0002        # piccola ricrescita "spontanea" anche nelle celle vuote
FOOD_DIFFUSION = 0.02     # quanto i nutrienti si spargono verso le celle vicine
FOOD_CLICK_AMOUNT = 1.0   # cibo aggiunto con il click sinistro
FOOD_CLICK_RADIUS = 5     # raggio (in celle) del cibo aggiunto col click

# --- Popolazione --------------------------------------------------------------
START_BACTERIA = 40
MAX_BACTERIA = 900        # tetto di sicurezza per non bloccare il computer

# --- Energia e metabolismo (MANGIARE) -----------------------------------------
START_ENERGY = 60.0
EAT_RATE = 0.035          # nutriente prelevato per tick, per unità di raggio
FOOD_TO_ENERGY = 40.0     # energia ottenuta da 1.0 di nutriente (poi moltiplicata per l'efficienza)
BASE_METABOLISM = 0.025   # costo fisso per tick, per unità di area (raggio²)
MOVE_COST = 0.012         # costo del movimento (∝ velocità² × raggio)
SENSE_COST = 0.0004       # costo di mantenere i sensori (∝ raggio di percezione)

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
CORPSE_TICKS = 90         # per quanti tick resta visibile il cadavere (solo grafica)

# --- Movimento ----------------------------------------------------------------
MAX_TURN = 0.25           # rotazione massima per tick (radianti)
FRICTION = 0.85           # attrito del mezzo (velocità mantenuta per tick)
PUSH_STRENGTH = 0.5       # quanto i batteri si spingono quando si sovrappongono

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

# --- Cervello (AI) ------------------------------------------------------------
# Piccola rete neurale: ingressi -> strato nascosto -> uscite (rotazione, spinta)
BRAIN_HIDDEN = 6

# --- Grafico popolazione ------------------------------------------------------
HISTORY_LEN = 260         # punti nel grafico storico
HISTORY_EVERY = 15        # un punto ogni N tick
