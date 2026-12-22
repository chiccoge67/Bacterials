# CLAUDE.md — contesto del progetto BACTERIALS

Questo file serve a Claude per ricordare, da una sessione all'altra, cosa è
BACTERIALS, come è fatto e cosa abbiamo deciso. Va tenuto aggiornato insieme
al manuale a ogni modifica delle regole.

## Il progetto

- Simulazione in Python + pygame di una colonia di batteri con un cervello
  neurale (AI) e un genoma che muta a ogni divisione.
- Autore: Chicco. Scrive in italiano: rispondere, commentare il codice e
  scrivere i documenti in italiano.
- Repository: https://github.com/chiccoge67/Bacterials. Si lavora sul branch
  `claude/project-thread-ggmi2u`, che è anche il branch di default (non esiste
  `main`, quindi niente pull request).
- Copia locale di Chicco (Mac, OneDrive):
  `/Users/chicco/Library/CloudStorage/OneDrive-Personale/Python/BACTERIALS`.
  Dopo ogni modifica i file cambiati vanno copiati anche lì.

## Regole fisse di lavoro

1. **Manuale sempre aggiornato.** `manuale.html` è generato da
   `genera_manuale.py` (legge i valori da `config.py`). A ogni modifica delle
   regole: aggiornare il testo della sezione giusta e aggiungere una voce in
   cima a `CRONOLOGIA`, poi `python genera_manuale.py`.
2. **Questo CLAUDE.md sempre aggiornato**, come il manuale.
3. Aggiornare anche `README.md` (sezione "Regole attuali").
4. Tutti i parametri delle regole stanno in `config.py`, con un commento in
   italiano. Niente numeri magici nel resto del codice.
5. **Si lavora solo sulla versione C++** (`cpp/`, deciso da Chicco il 22/12). La
   versione Python non si tocca più. Le regole nuove vanno in
   `cpp/src/parametri.def`; poi si lanciano le prove (vedi "Versione C++").
6. Prima di consegnare: prova di equilibrio a lungo termine (almeno 6.000–8.000
   tick, senza grafica) e uno screenshot per controllare il disegno.

## File

- `config.py` — tutte le regole e i parametri
- `genome.py` — geni, cervello (rete neurale con numpy, `think_all` in blocco,
  forma variabile, apprendimento, imitazione), mutazioni (vegetariano→carnivoro,
  carnivoro→cannibale, mutazioni di forma del cervello)
- `bacterium.py` — sensi, movimento, metabolismo, acqua, riposo e letargo,
  caccia, divisione
- `environment.py` — campi chimici a grana grossa (chemiotassi, quorum,
  tossine, rifiuti, fagi, temperatura, pH) e albero delle specie
- `world.py` — oasi e zone fertili, pozze, cadaveri, griglie spaziali, urti,
  radio dei carnivori, allarme dei vegetariani, statistiche
- `render.py` — camera con zoom e pan, minimappa, disegno contestuale, pannello
- `main.py` — finestra, comandi e avvio da riga di comando (`--veloce`, `--seme`, `--carica`)
- `tools.py` — salvataggio/caricamento (pickle compresso), esportazione CSV, modalità veloce senza grafica,
  campioni (`salvataggi/campioni/`) e arena
- `sounds.py` — suoni sintetizzati con numpy (nessun file audio)
- `colonies.py` — colonie, batteriocine, alleanze, guerre, incroci e ibridi
- `predators.py` — protozoi (predatori esterni) e cacciatori di protozoi
- `dashboard.py` — dashboard a schede (TAB) e parametri in tempo reale
- `biology.py` — biologia reale: lista `MIGLIORIE` (numerata nel manuale), campi
  (ossigeno, acetato, ferro, siderofori, esoenzimi, segnali di morte, luce,
  stagioni) e `Biology.cell()` che imposta i fattori `bio_*` del batterio
- `natura.py` — secondo blocco di migliorie (`MIGLIORIE_NATURA`, aggiunte in
  coda a `biology.MIGLIORIE`): Bdellovibrio, profagi, T6SS, azoto, umidità,
  sale, sorgente calda, corpi fruttiferi, vento, record e diversità
- `genera_manuale.py` → `manuale.html` (le regole solo C++ le legge da `cpp/parametri.txt`)

## Comandi

SPAZIO pausa · N passo · +/- velocità del tempo · ↑/↓ velocità di movimento dei
batteri · A/D/W/Z sposta la vista (Z = giù, tastiera italiana; MAIUSC veloce) ·
rotellina o E/Q zoom (Q non esce) · click sulla minimappa per centrare · click
sinistro cibo/selezione · click destro nuovo batterio · C centra · F cibo ·
S sensi · T mappe dell'ambiente · G albero delle specie · R reset · ESC esce.
TAB dashboard (8 schede in C++, parametri live) · F12 foto della finestra.
Strumenti: F1/? elenco comandi · K salva · L carica · H grafici · B cervello ·
V evento · 1-5 pennelli (oasi, muro, acqua, tossine, gomma), 0 nessuno ·
X regioni isolate · M veloce · J CSV · I segui con diario · U suoni ·
Y microscopio · 8 colorante · F2 missioni · F3 macchina del tempo ·
F4 altro futuro (solo C++) ·
6/7 allevamento (premia/punisci col click) · O salva campione · P arena.

## Regole della simulazione decise con Chicco (in ordine)

1. Mutazione carnivora: quando il cibo scarseggia possono nascere batteri che
   mangiano altri batteri. Nomi: **vegetariani** e **carnivori**.
2. Il colore ROSSO è riservato ai carnivori.
3. Carnivori più lenti, ma si scambiano informazioni via radio entro un raggio
   e cacciano in branco.
4. Frecce SU/GIÙ = velocità di movimento; +/- = velocità del tempo.
5. Cibo che ricresce lentamente.
6. Consumo ∝ velocità², scatto per fuggire, rallentare con poca energia, da
   fermi si recupera; carnivori con metabolismo più lento.
7. Campo 30000×20000 con vista, pan e minimappa cliccabile. Popolazione
   massima `MAX_BACTERIA` = 1500 per le prestazioni (nel C++ 10.000, regola 45).
8. Cibo solo nelle oasi; il cibo mangiato ricresce in un'altra oasi (quella con
   meno batteri); le oasi esaurite si seccano e rinascono altrove; nel deserto
   si segue il "profumo" delle oasi.
9. Zoom contestuale; urti senza sovrapposizioni.
10. Carnivori: vita ×5, metabolismo al 10%; coda 2 px; due occhi animati.
    Chicco ha scelto che i carnivori mangino **solo prede**
    (`CARNIVORE_PLANT_FACTOR = 0`).
11. Cadaveri per `CORPSE_TICKS` = 500 tick, cibo per i carnivori; gene *dieta*:
    predatori (rosso vivo) e saprofagi (rosso scuro). Dopo un urto si sceglie
    la direzione più libera.
12. Cannibali (bordo giallo): mutano quando le prede scarseggiano, mangiano
    carnivori ma danno la priorità ai vegetariani.
13. Allarme dei vegetariani con passaparola (fuga dal lato opposto); richiamo
    dei carnivori ripetuto fino a `CALL_HOPS` passaggi.
14. Oasi dimezzate (60) e raggruppate in 5 zone fertili. Vista: vegetariani
    30 px, carnivori 100 px. L'allarme dei vegetariani si passa entro 260 px,
    il doppio del richiamo dei carnivori (130 px). Pozze d'acqua vicino alle
    oasi: riserva d'acqua, sete, morte per disidratazione.
15. Riposo corretto (prima era un bug: da fermo il vegetariano consumava più di
    quanto recuperava). Ora un vegetariano fermo non consuma e si ricarica;
    sotto il 10% di energia si ferma da solo; a energia zero va in **letargo**
    per 1000 tick e poi si risveglia ricaricato invece di morire.

16. Ambiente realistico (le 10 idee, tutte richieste da Chicco): chemiotassi
    sui nutrienti diffusi; quorum sensing; biofilm (solo dove c'è cibo,
    protegge da carnivori, tossine e fagi); spore; trasferimento genico
    orizzontale; tossine e resistenza; temperatura e pH con geni di
    tolleranza; rifiuti metabolici che avvelenano e acidificano; batteriofagi
    con epidemie nelle zone affollate; albero genealogico e specie (tasto G).
    Mappe dell'ambiente con il tasto T. Si beve anche dalla riva; il 15% dei
    posti è riservato ai carnivori (`VEG_POP_CAP`).

17. Intelligenza (le 10 idee, tutte richieste da Chicco): memoria a breve
    termine (senso `cibo_trend` + 2 neuroni ricordati, 13 ingressi);
    mappa mentale di cibo e pozza, ereditata dalle figlie; apprendimento in
    vita per rinforzo (rumore sulle uscite + traccia, ricompensa = energia
    guadagnata); cervello a forma variabile stile NEAT (fino a 10 neuroni,
    maschera delle connessioni, costo per connessione); imitazione dei vicini
    in forma; ruoli nel branco (gene `flank`: aggiratori e inseguitori);
    vedette (gene `sentinel`); mimetismo (gene `camo`) e falsi allarmi (gene
    `deceit`); parentela (stessa specie + colore simile: doni di energia,
    allarme più forte, niente cannibalismo, niente inganni); curiosità (gene
    `curiosity`).

18. Strumenti (le 10 idee, tutte richieste da Chicco): salvataggio e
    caricamento; grafici storici; cervello in diretta; eventi ambientali
    (siccità, glaciazione, inondazione, pioggia di antibiotici); pennelli da
    dio con muri; regioni isolate; modalità veloce; CSV per Excel italiano
    (`;` e virgola decimale); segui con diario; suoni.

19. AI avanzata (le 10 nuove idee, tutte richieste da Chicco): occhi veri a 8
    raggi (vicinanza × tipo: cibo +1, acqua +0.6, compagno +0.3, muro −0.5,
    nemico −1; calcolati in blocco con numpy in `World._eyes` ogni 2 tick);
    linguaggio (4ª uscita `voce`, sensi `voce_sentita`/`voce_lato`); previsione
    dei sensi futuri con pesi `Brain.w3` → sorpresa, ricompensa intrinseca e
    noia; piano di viaggio verso l'oasi (`World.plan_trip`); ormoni fame,
    paura (adrenalina), sazietà; sonno che ripassa i ricordi importanti
    (`episodes`, `dream`); fiducia negli allarmi per origine (`trust`);
    falchi e colombe (gene `aggression`, `World._contest`); finta morte (gene
    `thanatosis`, i saprofagi non ci cascano) e trappole vicino alle pozze
    (gene `ambush`); allevamento (pennelli 6/7) e arena dei campioni (O/P).
    Ora il cervello ha 27 ingressi e 4 uscite. I salvataggi vecchi si caricano
    ancora (`__setstate__` in Brain, Genome e World completa i campi nuovi).

20. AI di gruppo e cultura (altre 10 idee, tutte richieste da Chicco): 2
    celle di memoria con porta (`Brain.wc`/`wf`, sensi `cella_a`/`cella_b`,
    `attention_and_cells` in genome.py); attenzione sugli occhi (`Brain.att`
    + salienza, softmax); modello degli altri (gene `foresight`, `lead()`);
    cultura = `w2 − w2_born` (passa all'80% alle figlie, insegnata ai giovani,
    tradizione dei posti tra parenti); ruoli nel biofilm (gene `caste`:
    raccoglitore/riproduttore/difensore); costruzione (gene `builder`: muri
    temporanei in `World.built`, orti in `World.farms`); scambio e alleati
    (`allies`); sensi evolutivi (geni `eyesight`, `hearing`, `smell`, assenti
    sotto 0.1); gioco dei giovani vicino ad adulti parenti; indice di
    intelligenza (`World._measure_iq`, 100 = prima misura). Ora 29 ingressi.

21. Finestra: all'avvio occupa il 95% della larghezza e l'80% dell'altezza
    dello schermo (`WINDOW_W_FRAC`, `WINDOW_H_FRAC`), centrata; `main.py`
    ricalcola `C.VIEW_W`/`C.VIEW_H` prima di aprirla (VIEW_W/H in config sono
    solo il ripiego). Tutto il disegno legge `C.VIEW_W`/`C.VIEW_H` al momento.

22. Risveglio per il cibo: in letargo, ogni `DORMANCY_LOOK_EVERY` tick
    (dopo `DORMANCY_LOOK_MIN`) il batterio guarda sotto di sé e in 8
    direzioni fino alla vista; con cibo ≥ `DORMANCY_FOOD_WAKE` si sveglia con
    il 15% di energia (sopra la soglia di sfinimento), punta il cibo e se lo
    ricorda (`Bacterium.food_in_sight`).

23. Carnivori più forti (chiesto da Chicco, che qui ha voluto cambiare
    l'equilibrio): velocità 85% (resta sotto i vegetariani), `CATCH_REACH`
    1.3 (balzo), `PREY_SIZE_RATIO` 1.4, `PREDATION_EFFICIENCY` 0.9,
    `CARNIVORE_DIGEST` 40. Chicco ha cambiato a mano la finestra a 95% × 80%.

24. I carnivori mangiano i vegetariani in letargo e anche le spore
    (`SPORE_EDIBLE = True`, chiesto da Chicco). Prima il 40% dei bersagli dei
    carnivori era una spora che non potevano mangiare.

25. Notte del 21→22/12, simulatore realistico (carta bianca di Chicco fino alle
    9:00 Perth). Tipi di cibo: ogni oasi ha un `kind` (zuccheri/proteine/
    grassi, `FOOD_KINDS`, griglia `World.food_kind`), energia diversa, geni
    enzimi `protease`/`lipase` con costo, gusti imparati (`Bacterium.taste`,
    `pref`) che pesano odore (`World.taste_at`) e piano di viaggio.

26. Colonie (`colonies.py`): `COLONIES_START` = 5 colonie (3 nella zona
    centrale, 2 in un'altra), ognuna con nome, colore, specialità (gene più
    alto, `SPECIALTIES`), una specie a sé e `Bacterium.colony`. Batteriocine
    (gene `bacteriocin`, un campo chimico per colonia in `Colonies.field`,
    danno in `Environment.update`), rancore → guerra, alleanze contro la
    colonia più forte (`_alliances`), incroci con il pilo (gene `pilus`,
    `Bacterium.mate`, `Colonies.hybrid` alla divisione → colonia e specie
    nuove, alleate delle madri per `HYBRID_GRACE` tick). `is_kin` richiede la
    stessa colonia.
27. Fiumi (`World._make_rivers`, griglie `river` e `flow`): passano tra le
    case delle prime due colonie di ogni zona; corrente, annegamento (causa
    "annegato"), gene `swim` + `river_skill` imparata attraversando
    (`swim_power()`), occhi: fiume = muro per chi non nuota; `plan_trip`
    evita oasi oltre il fiume. La colonia nuotatrice nasce sulla riva.
28. Protozoi (`predators.py`): amebe che arrivano dal tick `PROTO_FIRST`,
    fagocitosi, divisione; cacciatori (gene `hunter` ≥ 0.5) li avvelenano a
    contatto o li infettano da dentro (escono `HUNTER_BURST` cacciatori).
29. Dashboard (`dashboard.py`, tasto TAB): 5 schede; la scheda Parametri
    scrive i valori direttamente nel modulo `config` (solo parametri letti
    come `C.NOME` al momento dell'uso; non si salvano in config.py).

30. Biologia reale (`biology.py`, notte del 21→22/12): elenco `MIGLIORIE`
    numerato nel manuale (contare onestamente). `Biology.update` calcola i
    campi ogni `ENV_UPDATE_EVERY` tick; `Biology.cell` imposta `b.bio_metab`,
    `bio_grow`, `bio_speed`, `bio_yield`, `bio_q`, `bio_divsize`, `bio_bias`
    che il codice per tick moltiplica. Nuovi geni aerobic, photo,
    siderophore, mutator, pigment, magneto. Traversata dei fiumi: i nuotatori
    in forze partono (`venture`) e in acqua nuotano di traverso alla corrente.
    Cacciatori: fiutano i protozoi (`HUNTER_SMELL`) e li inseguono (`hunt_t`).
    Sesta scheda "Biologia" nella dashboard.

31. Natura (`natura.py`, stessa notte): `World.natura`; `Natura.update`
    (azoto, umidità, sale, vento sulle spore) e `Natura.cell` (chiamata da
    `Environment.update` dopo `bio.cell`) che imposta `b.dry_k`, `temp_shift`,
    `rpos` e altri; `Natura.step` muove i Bdellovibrio (`natura.bdellos`,
    prede con `b.bdello` > 0 ferme); `syringe` dal ciclo delle coppie in
    `world.py`. Nuovi geni gram, capsule, t6ss, nfix, osmo. Fagi temperati in
    `environment.py` (`b.prophage`). Mappe T: azoto, umidità, sale. F12 foto.
    Notizie in diretta in `draw_hud` (log delle colonie + `natura.news`).
    Terzo blocco (sempre in `natura.py`): geni sulfur e quench, zolfo della
    sorgente, riciclo di azoto/ferro, uccidi il vincitore (`natura.sp_frac`),
    beta-lattamasi, spegnitori di quorum (`quench_max`/`quench_col`), notti
    fredde e giorni lunghi (biology.py), vento di stagione. L'elenco
    `biology.MIGLIORIE` ha 200 voci, ordinate per gruppo (titoli tutti diversi).

32. Versione C++ (chiesta da Chicco, con SDL2): porting completo in `cpp/`,
    stesse regole e stesso disegno, circa 20 volte più veloce. La versione
    Python resta e continua a funzionare.

33. Cibo elastico (solo C++, `cpp/src/elastic.*`, chiesto da Chicco): ogni granulo
    (uno per cella) ha una molla verso il suo posto e urta gli 8 vicini (solo
    quando si avvicinano). Chi si muove, batteri e protozoi, lo spinge
    soprattutto di lato (`FOOD_PUSH`, `FOOD_PUSH_SIDE`); poi rimbalza e torna
    quasi al suo posto (`FOOD_SETTLE`, al massimo `FOOD_SETTLE_MAX` px). Si
    mangia il granulo davvero più vicino (`ElasticFood::cell_under`, usata da
    `food_at`, `taste_at`, `eat`). Si calcolano solo i granuli in moto
    (`moving`), circa 26.000 con la popolazione piena: +3 ms a tick.
    `FOOD_PUSH = 0` spegne tutto. Popolazioni a 8000 tick (vegetariani e
    carnivori): seme 2 1065 e 210, seme 5 1126 e 149, seme 7 1125 e 150.

34. Onnivori (solo C++, chiesto da Chicco): specie a sé, prevalentemente
    carnivora (`Genome::omnivore`, sempre anche `predator`), arancione con bordo
    verde. Un gruppo arriva da fuori (`World::omnivores_arrive`) con una colonia
    sua; se si estingue ne arriva un altro. Senza prede (né viste né segnalate) e
    con fame pascola (`Bacterium::grazing`, `hunting()`); il vegetale rende un
    decimo (`OMNI_PLANT_ENERGY`) della stessa quantità presa da una preda. Per
    dividersi serve carne (`meat`, `OMNI_MEAT_TO_DIVIDE`): scelta di Claude, se no
    col metabolismo lento si moltiplicherebbero di solo vegetale. Radio e branco
    separati dai carnivori; in `Stats` sono contati a parte. I carnivori restano
    come prima (solo prede). A 8000 tick (vegetariani, carnivori, onnivori): seme 2
    1073, 187, 15 (secondo gruppo); seme 5 1116, 159, 0; seme 7 1003, 232, 41.
35. Forme dei cibi (solo C++, chiesto da Chicco): zuccheri a quadrifoglio, proteine
    ovali, grassi esagonali (`FOOD_SHAPE`, `in_grain` in render.cpp). Solo disegno.

36. Dieci idee nuove (solo C++, chieste tutte da Chicco il 22/12, dalla più semplice alla
    più difficile, consegnate a tappe). Parametri in `parametri_nuovi.def`: il primo di
    ogni sezione spegne la regola. I caratteri ereditari nuovi sono "tratti"
    (`tratti.def`, `Genome::traits`), separati dai geni per non toccare il confronto con Python.
37. Terreno vario (`terrain.*`, `TERRAIN`): fango, gel, rocce (= muri) e cunicoli
    (`Bacterium::ground`, ricalcolato a ogni tick). Nei cunicoli entra solo chi è piccolo.
38. Forma del corpo (`SHAPES`, tratti elong, curl, flagella): `sphere()`, `long_rod()`,
    `spiral()`, `flagella()`; ogni colonia parte con la sua (`World::found_shapes`).
39. Corpi morbidi (`SOFT_BODIES`): membrana di 16 punti (`soft`), strozzatura prima della
    divisione (`pinch`, `DIVIDE_TICKS`). A 8000 tick (vegetariani, carnivori, onnivori):
    seme 2 973, 295, 5; seme 5 902, 226, 15; seme 7 979, 296, 0. Vince una forma diversa in ogni partita.
40. Microscopio (`microscope.cpp`, tasto Y, tasto 8 cambia colorante). Solo disegno.
41. Acqua che si muove (`currents.*`, `CURRENTS`): fluido su celle da 100 px ogni 4 tick; `at()` per i
    batteri, `carry()` per i campi chimici, `carry_food()` sposta granuli interi. Costo quasi nullo.
42. Missioni (`missions.*`, F2): `Missions::spend()` conta gli interventi. Equilibrate con il giocatore
    automatico di `prove/missioni.cpp`: senza interventi si perde quasi sempre.
43. Macchina del tempo (`timeline.*`, F3): fotografie compresse (`pack_world`) entro `REWIND_MEMORY` MB. Un mondo
    ricaricato deve rifare lo STESSO futuro (`prove/tempo.cpp`): ogni campo nuovo va salvato. A 8000 tick
    (vegetariani, carnivori, onnivori): seme 2 1007, 251, 14; seme 5 961, 293, 21; seme 7 983, 244, 48.
44. Simbiosi (`symbiosis.*`, `SYMBIOSIS`, tratti vitamins e aminos): la via più inutile si perde alla nascita
    (`inherit`), chi cambia dipendenza fonda una specie; `partners()` = si scambiano quello che manca.
45. Colonie enormi (`BIG_COLONIES` = 10.000, `BIG_FOOD`): usare sempre `World::max_bacteria()`, mai `MAX_BACTERIA`;
    durante le missioni vale il limite normale (`huge()`). Più core con `parallel()` (`parallel.*`): solo per
    calcoli senza numeri a caso in cui ognuno cambia sé stesso; la partita dev'essere identica con `THREADS = 1`.
46. Vita multicellulare (`multicell.*`, `MULTICELL`, tratti adhesion, bodysize, somatic): legami `bonds`, corpi
    `organisms` ricalcolati a ogni tick, `Bacterium::body`, `body_size`, `soma`; `bulk()` = ingombro per i carnivori.
    A 8000 tick, con tutto acceso (vegetariani, carnivori, cellule in corpi): seme 2 5058, 942, 208; seme 5
    3542, 1569, 167; seme 7 3990, 2350, 95; corpo più grande 24 cellule; da 14 a 37 coppie di specie
    inseparabili. Un tick con 5.000-7.000 batteri costa 40-60 ms con 4 core (il disegno 3-10 ms).

## Versione C++ (`cpp/`)

- Un file C++ per ogni file Python, con gli stessi nomi (tabella in
  `cpp/README.md`). In più: `canvas.*` (figure con gli arrotondamenti di pygame,
  disegnate via software e poi copiate nella finestra SDL2), `rng.h`, `util.h`.
- Regole: valori in `src/parametri.def` e `src/geni.def`; `parametri.txt` è
  quello che Chicco modifica senza ricompilare. Dopo aver cambiato un `.def`:
  cancellare `parametri.txt` e rigenerarlo con `./bacterials --scrivi parametri.txt`
  (altrimenti i valori vecchi del file vincono su quelli nuovi).
- Compilare: `./compila.sh` (`-DPROVE=ON` anche per le prove).
- Prove: `prove/parametri.py`, `prove/confronto.py` (stessa partita numero per
  numero: il C++ estrae i numeri a caso nello stesso ordine del Python;
  una regola spenta non deve estrarre numeri a caso, se no il confronto salta),
  `prove/confronto_foto.py`, `build/prova_salvataggio`, `build/prova_cibo`,
  `build/prova_onnivori`, `build/prova_corpi`, `prova_acqua`, `prova_missioni`, `prova_tempo`, `prova_simbiosi`, `prova_multicellulare`.
  Prove lanciate insieme: aggiungere `THREADS=1`, se no si rubano i core. Il
  confronto con Python spegne le regole nate solo in C++ (`NEW_RULES` in
  `confronto.py`, `ONLY_CPP` in `parametri.py`): aggiungere lì ogni regola nuova.
- I puntatori ai batteri morti valgono solo per pochi tick (`World::graveyard`):
  chi deve ricordare un batterio a lungo usa un `BacteriumPtr`.
- Salvataggi `.bct` e campioni `.bcc`: se si aggiunge un campo a World,
  Bacterium o Genome va aggiunto anche in `tools.cpp`: in fondo a `save_fields`,
  con `SAVE_VERSION` + 1 e `if (ar.version >= N)`, così i file vecchi si caricano.
- Misure (22/12, ~1275 batteri, stesso computer): Python 150-175 ms a tick,
  C++ circa 8 ms (127 tick al secondo); disegno 3-5 ms. A 8000 tick, vegetariani
  e carnivori: seme 2 1086 e 189, seme 5 1131 e 144, seme 7 1093 e 182.

## Prossimi lavori

Nessuna richiesta aperta: le dieci idee della regola 36 sono tutte fatte. Chiedere a Chicco cosa vuole aggiungere.

## Problemi noti

- Equilibrio a lungo termine: fino a ~6000 tick vegetariani e carnivori
  convivono (semi 2, 5, 7). Dopo, i carnivori calano molto (da ~280 a 10–40)
  e nel seme 5 calano anche i vegetariani (colonia lontana dalle oasi piene,
  molti in letargo o spore). Chicco ha deciso di NON tarare: "lasciamo che
  le cose evolvano naturalmente". Non correggere l'equilibrio a mano se non
  lo chiede lui. Con l'AI di gruppo (prova del 21/12): seme 2 a 8000 tick
  788 vegetariani e 272 carnivori; seme 5 498 vegetariani e solo 2 carnivori.
  Con il risveglio per il cibo: seme 2 1065 vegetariani e 210 carnivori;
  seme 5 344 vegetariani e carnivori estinti a 8000 tick.
  Con colonie, fiumi, protozoi e biologia (notte del 22/12, 8000 tick): seme 2
  1037 vegetariani e 238 carnivori, 24 traversate, 31 protozoi uccisi; seme 5
  1101 e 175, 30 traversate, 26 protozoi uccisi. Con tutte le 200 migliorie
  (8000 tick): seme 2 1021 vegetariani e 229 carnivori, 5 colonie vive, 11
  traversate, 566 uccisi dal Bdellovibrio, Gram-positivi saliti a 263 (il
  Bdellovibrio li seleziona); seme 5 1010 e 265, 18 traversate. Un tick con
  ~1275 batteri costa circa 130–150 ms.
- Indice di intelligenza: la base (100) è la prima misura, presa quando la
  colonia è piccola e il cibo abbonda, quindi poi il QI sta sotto 100
  (55–78 nelle prove). Muri costruiti e difensori del biofilm per ora
  compaiono raramente (gene `builder` medio 0.2, biofilm raro).

## Note tecniche

- Prove senza grafica: creare un `World()`, chiamare `w.step()` in ciclo e
  leggere `w.stats()`. Con 1300–1500 batteri un tick costa circa 50–70 ms
  (dopo l'AI avanzata; il collo di bottiglia è `_vegetarian_alarm`).
- I costi dei geni chimici e dell'ambiente vanno moltiplicati per il fattore
  di metabolismo dei carnivori (0.1), altrimenti i carnivori si estinguono.
- Per gli screenshot senza finestra: `SDL_VIDEODRIVER=dummy` (e `SDL_AUDIODRIVER=dummy`).
- `salvataggi/` ed `esportazioni/` sono in `.gitignore`.
- L'equilibrio vegetariani/carnivori è delicato: dopo ogni modifica
  controllare che nessuna delle due specie si estingua o domini.
