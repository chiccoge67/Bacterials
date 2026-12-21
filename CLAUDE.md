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
5. Prima di consegnare: prova di equilibrio a lungo termine (almeno 6.000–8.000
   tick, senza grafica) e uno screenshot per controllare il disegno.

## File

- `config.py` — tutte le regole e i parametri
- `genome.py` — geni, cervello (rete neurale con numpy, `think_all` in blocco),
  mutazioni (vegetariano→carnivoro, carnivoro→cannibale)
- `bacterium.py` — sensi, movimento, metabolismo, acqua, riposo e letargo,
  caccia, divisione
- `environment.py` — campi chimici a grana grossa (chemiotassi, quorum,
  tossine, rifiuti, fagi, temperatura, pH) e albero delle specie
- `world.py` — oasi e zone fertili, pozze, cadaveri, griglie spaziali, urti,
  radio dei carnivori, allarme dei vegetariani, statistiche
- `render.py` — camera con zoom e pan, minimappa, disegno contestuale, pannello
- `main.py` — finestra e comandi
- `genera_manuale.py` → `manuale.html`

## Comandi

SPAZIO pausa · N passo · +/- velocità del tempo · ↑/↓ velocità di movimento dei
batteri · A/D/W/Z sposta la vista (Z = giù, tastiera italiana; MAIUSC veloce) ·
rotellina o E/Q zoom (Q non esce) · click sulla minimappa per centrare · click
sinistro cibo/selezione · click destro nuovo batterio · C centra · F cibo ·
S sensi · T mappe dell'ambiente · G albero delle specie · R reset · ESC esce.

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
   massima `MAX_BACTERIA` = 1500 per le prestazioni.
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

## Prossimi lavori richiesti da Chicco

Le 10 idee sull'intelligenza (richiesta: implementarle tutte): memoria a breve
termine; mappa mentale di cibo e acqua; apprendimento in vita; cervello che
evolve la forma (stile NEAT); imitazione dei vicini in salute; ruoli nel branco
dei carnivori (inseguitori e chi taglia la strada); vedette tra i vegetariani;
mimetismo e falsi allarmi; cooperazione tra parenti; gene di curiosità
(esplorare o sfruttare).

## Problemi noti

- In alcune partite (per esempio seme 5) dopo ~6000 tick la colonia resta
  lontana dalle oasi piene: i batteri a corto di energia non riescono a
  viaggiare per migliaia di pixel e sopravvivono in letargo o come spore.
  La mappa mentale e la curiosità dovrebbero aiutare.

## Note tecniche

- Prove senza grafica: creare un `World()`, chiamare `w.step()` in ciclo e
  leggere `w.stats()`. Con 1500 batteri un tick costa circa 40–50 ms.
- I costi dei geni chimici e dell'ambiente vanno moltiplicati per il fattore
  di metabolismo dei carnivori (0.1), altrimenti i carnivori si estinguono.
- Per gli screenshot senza finestra: `SDL_VIDEODRIVER=dummy`.
- L'equilibrio vegetariani/carnivori è delicato: dopo ogni modifica
  controllare che nessuna delle due specie si estingua o domini.
