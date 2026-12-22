# BACTERIALS

Simulazione in Python + pygame di una colonia di batteri. Ogni batterio ha un
piccolo **cervello neurale** (AI) e un **genoma** che muta a ogni divisione: la
selezione naturale fa emergere da sola i tratti più adatti all'ambiente.

## Avvio

```bash
pip install -r requirements.txt
python main.py
```

**Versione C++** (cartella [`cpp/`](cpp/README.md)): è la versione su cui si lavora,
con le regole nuove, molto più veloce. `cd cpp && ./compila.sh && ./bacterials`

## Comandi

| Tasto / mouse | Azione |
|---|---|
| SPAZIO | pausa / riprendi |
| N | un passo alla volta (in pausa) |
| + / - | velocità del tempo |
| ↑ / ↓ | velocità di movimento dei batteri |
| A / D / W / Z | sposta la vista (sinistra, destra, su, giù); MAIUSC = veloce |
| C | centra la vista sul batterio selezionato |
| Click sulla minimappa | centra la vista su quel punto |
| Click sinistro | aggiunge cibo, oppure seleziona un batterio |
| Click destro | aggiunge un nuovo batterio |
| F | mostra / nasconde i nutrienti |
| S | mostra i raggi di percezione |
| T | mappe dell'ambiente (temperatura, pH, tossine, rifiuti, fagi, quorum, nutrienti) |
| G | albero genealogico delle specie |
| R | ricomincia |
| Rotellina, E / Q | zoom avanti / indietro |
| ESC | esci |

Il campo di gioco è 30000×20000 pixel: la finestra (all'avvio il 95% della larghezza e l'80% dell'altezza dello schermo) ne mostra una porzione (la vista) e la minimappa in basso a destra mostra tutto il campo.

Senza grafica: `python main.py --veloce 20000 --seme 3` (alla fine salva ed esporta i CSV).

## Strumenti

F1 o ? elenco comandi · K salva · L carica · H grafici storici · B cervello del selezionato · V evento ambientale ·
1-5 pennelli (oasi, muro, acqua, tossine, gomma), 0 nessuno · X regioni isolate · M modalità veloce · J esporta CSV ·
I segui un batterio con il suo diario · U suoni ·
6 / 7 allevamento (click per premiare / punire) · O salva il selezionato come campione · P arena dei campioni.

## Regole attuali (tutte in `config.py`)

- **Cibo**: esiste solo nelle oasi (60, raggruppate in 5 zone fertili), il resto è deserto. Il cibo mangiato ricresce nell'oasi con meno batteri; le oasi svuotate si seccano e ne nasce una nuova in un'area diversa. Nel deserto i batteri seguono il profumo delle oasi.
- **Cibo elastico** (solo C++, parametri `FOOD_PUSH`... in `cpp/parametri.txt`): chi passa sposta i granuli, l'urto si propaga a quelli vicini, poi rimbalzano e tornano quasi al loro posto se non vengono mangiati.
- **Forme dei cibi** (solo C++, `FOOD_SHAPE`): zuccheri a quadrifoglio, proteine ovali, grassi esagonali.
- **Terreno vario** (solo C++, `TERRAIN`): fango (rallenta, ma tiene l'umidità), gel (rallenta, ma filtra le tossine), rocce con cunicoli dove solo i piccoli si nascondono.
- **Forma del corpo** (solo C++, `SHAPES`): sfere, bastoncini, bastoncini lunghi, spirali e flagelli si ereditano e mutano, ognuno con vantaggi e costi.
- **Corpi morbidi** (solo C++, `SOFT_BODIES`): i corpi si ammaccano negli urti e si strozzano prima di dividersi.
- **Microscopio** (solo C++, tasto Y): campo chiaro, contrasto di fase, fluorescenza dei geni (tasto 8).
- **Acqua che si muove** (solo C++, `CURRENTS`): correnti e vortici trascinano batteri, cibo e sostanze; chi nuota lascia una scia.
- **Missioni** (solo C++, F2): sei obiettivi con tempo, interventi contati e stelle.
- **Macchina del tempo** (solo C++, F3): si torna indietro, si cambia un parametro e si confrontano due futuri (F4 per passare dall'uno all'altro).
- **Simbiosi** (solo C++, `SYMBIOSIS`): vitamine e amminoacidi passano tra specie; chi smette di fabbricarli risparmia ma dipende dal partner.
- **Colonie enormi** (solo C++, `BIG_COLONIES`): fino a 10.000 batteri, lavoro diviso tra i core.
- **Vita multicellulare** (solo C++, `MULTICELL`): cellule che restano unite, con soma, germe e gemme.
- **Tipi di cibo**: zuccheri (verde, ×1), proteine (arancio, ×1.6, servono proteasi) e grassi (giallo, ×2.4, servono lipasi). I batteri imparano quale cibo rende di più e lo cercano.
- **Colonie**: 5 colonie con nome, colore e specialità competono con le batteriocine, vanno in guerra, si alleano contro la più forte e si incrociano: gli ibridi fondano colonie e specie nuove.
- **Fiumi**: separano le colonie; chi non sa nuotare annega; il nuoto si evolve (gene) e si impara attraversando.
- **Protozoi**: amebe predatrici che arrivano dall'esterno; i batteri cacciatori le avvelenano e le uccidono da dentro.
- **Dashboard** (TAB): panoramica, colonie, ecologia, evoluzione dei geni, biologia e parametri modificabili in tempo reale.
- **Biologia reale** (`biology.py`): un elenco numerato di migliorie prese dai batteri veri (ossigeno, luce, giorno e notte, stagioni, fase di latenza, persistenti, filamenti, sciamatura, siderofori, CRISPR, trasduzione, fermentazione, diauxia...). Il secondo blocco (`natura.py`) aggiunge Bdellovibrio (piccoli predatori che mangiano la preda da dentro), fagi temperati, siringa T6SS, parete di Gram e capsula, azoto e azotofissatori, umidità, sale, sorgente calda, corpi fruttiferi, vento sulle spore protozoi che evolvono, chemiolitotrofi dello zolfo, spegnitori di quorum, notti fredde e vento di stagione. In tutto 200 migliorie, elencate e numerate nel manuale.
- **Mangiare**: ogni tick il batterio preleva nutrienti dalla cella in cui si trova (più è grande, più mangia) e li trasforma in energia secondo il gene *efficienza*.
- **Metabolismo**: costo fisso ∝ area, costo di movimento ∝ velocità², costo dei sensori, e un costo per i geni "di lusso" (velocità, efficienza).
- **Muoversi**: il cervello riceve 29 sensi (naso, 8 occhi con attenzione, memoria, 2 celle di memoria lunga, voce sentita, sorpresa, ormoni) e decide rotazione, spinta, scatto e voce. Il consumo cresce con il quadrato della velocità; con poca energia rallentano, da fermi consumano meno e recuperano energia.
- **Acqua**: pozze vicino alle oasi. La riserva d'acqua cala sempre; con sete il batterio va alla pozza più vicina a bere; a riserva vuota si disidrata e può morire di sete.
- **Vista**: i vegetariani vedono a 30 px, i carnivori a 100 px. L'allarme dei vegetariani si passa entro 260 px, il doppio del richiamo dei carnivori.
- **Riposo e letargo**: un vegetariano fermo non consuma e si ricarica; sotto il 10% di energia si ferma da solo; a energia zero va in letargo per 1000 tick e poi si risveglia ricaricato invece di morire; se in letargo vede del cibo vicino si riprende subito e va a mangiare.
- **Ambiente realistico**: chemiotassi sui nutrienti che si diffondono, quorum sensing e biofilm, spore, trasferimento genico orizzontale, tossine e resistenza, temperatura e pH con geni di tolleranza, rifiuti metabolici, batteriofagi. Tasto T per vedere le mappe dell'ambiente.
- **Specie**: le linee che si allontanano geneticamente dal fondatore diventano nuove specie; tasto G per l'albero genealogico.
- **Intelligenza**: memoria a breve termine, mappa mentale di cibo e acqua, apprendimento durante la vita, cervello che evolve la forma, imitazione, ruoli nel branco (inseguitori e aggiratori), vedette, mimetismo e falsi allarmi, cooperazione tra parenti, curiosità.
- **AI avanzata**: occhi veri a 8 raggi; linguaggio che evolve (uscita voce); previsione del futuro con sorpresa e curiosità intrinseca; pianificazione del viaggio verso l'oasi; ormoni (fame, paura, sazietà); sonno che consolida i ricordi; fiducia e reputazione negli allarmi; falchi e colombe per il cibo conteso; finta morte e trappole dei carnivori vicino alle pozze; allevamento con il mouse e arena dei campioni.
- **AI di gruppo e cultura**: cervello ricorrente con celle di memoria; attenzione sui raggi degli occhi; modello degli altri (si mira dove l'altro sta andando); cultura che passa a figlie e giovani senza i geni; ruoli nel biofilm (raccoglitori, riproduttori, difensori); muri e orti costruiti dai batteri; scambio di informazioni e alleanze; sensi che evolvono (vista, udito, olfatto); gioco dei giovani; indice di intelligenza (QI) della colonia nel pannello.
- **Crescere**: con energia in eccesso il raggio aumenta fino alla *taglia di divisione*.
- **Moltiplicarsi**: scissione binaria in due figlie con metà energia e metà area; ogni figlia eredita il genoma con mutazioni casuali (geni + pesi del cervello).
- **Morire**: per fame (solo carnivori), sete, vecchiaia (gene *età massima*) o predazione. Chi muore di fame o vecchiaia lascia un cadavere per 500 tick, cibo per i carnivori saprofagi; poi si decompone in nutrienti.
- **Dieta dei carnivori**: il gene *dieta* li specializza in predatori (rosso vivo) o saprofagi (rosso scuro).
- **Cannibali**: quando le prede scarseggiano alcuni carnivori mutano in cannibali (bordo giallo), che mangiano anche altri carnivori ma preferiscono sempre i vegetariani.
- **Allarme e richiamo**: un vegetariano che vede un carnivoro dà l'allarme, che passa di compagno in compagno e fa fuggire tutti; un carnivoro che vede una preda richiama il branco, e il richiamo viene ripetuto dai compagni.
- **Urti**: niente sovrapposizioni; dopo un urto il batterio sceglie la direzione più libera.
- **Onnivori** (solo C++, parametri `OMNI_...`): una specie nuova, arancione con il bordo verde. Caccia come i carnivori; senza prede e con fame mangia anche il cibo vegetale, che le rende un decimo. Per dividersi le serve carne.
- **Carnivori**: con il cibo scarso un vegetariano può mutare in carnivoro (rosso). I carnivori sono un po' più lenti (85%), catturano con un balzo e possono mangiare prede fino a 1,4 volte la loro taglia ma si segnalano le prede via radio, cacciano in branco e dividono il pasto.

## File

- `config.py` — tutte le regole e i parametri
- `genome.py` — geni, cervello neurale, mutazioni
- `bacterium.py` — comportamento del singolo batterio
- `environment.py` — campi chimici, temperatura, pH e albero delle specie
- `tools.py` — salvataggi, CSV, modalità veloce, campioni e arena
- `sounds.py` — suoni
- `colonies.py` — colonie, alleanze, guerre, incroci
- `predators.py` — protozoi e cacciatori
- `dashboard.py` — dashboard (TAB) e parametri in tempo reale
- `biology.py` — migliorie di biologia reale (elenco numerato)
- `natura.py` — secondo blocco di migliorie (Bdellovibrio, profagi, azoto, sale...)
- `world.py` — terreno, popolazione, interazioni, statistiche
- `render.py` — grafica e pannello
- `main.py` — finestra e comandi
- `cpp/` — la versione C++ con SDL2 (vedi `cpp/README.md`)

## Manuale

Apri `manuale.html` nel browser per la descrizione completa di batteri e regole.
Dopo ogni modifica alle regole si rigenera con `python genera_manuale.py`
(i valori numerici vengono letti da `config.py`).
