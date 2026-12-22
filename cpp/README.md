# BACTERIALS in C++

La simulazione riscritta in C++ con SDL2, molto più veloce di quella in Python.
**Dal 22/12/2026 si lavora solo qui**: la versione Python nella cartella sopra
continua a funzionare, ma non ha le regole nuove (la prima è il cibo elastico).

## Compilare e avviare (Mac)

```bash
cd cpp
./compila.sh       # la prima volta installa da solo cmake, sdl2 e sdl2_ttf con Homebrew
./bacterials
```

Senza lo script: `brew install cmake pkgconf sdl2 sdl2_ttf`, poi
`cmake -S . -B build && cmake --build build -j`.

Opzioni: `--seme N` (stessa partita a ogni avvio), `--carica FILE`,
`--veloce TICK` (senza finestra: alla fine salva ed esporta i CSV).

## Cambiare le regole

Tutte le regole sono in `parametri.txt`: cambia un numero, salva, riavvia. **Non
serve ricompilare.** Una riga sbagliata viene segnalata all'avvio e ignorata.
Per riavere un file pulito: cancellalo e lancia `./bacterials --scrivi parametri.txt`.

## Cosa cambia rispetto a Python

- Solo qui: **cibo elastico** (`FOOD_PUSH` e seguenti), **onnivori** (`OMNI_...`), **forme dei
  cibi** (`FOOD_SHAPE`) e tutte le regole di `src/parametri_nuovi.def`: terreno vario,
  forma del corpo, corpi morbidi, microscopio (tasti Y e 8), acqua che
  si muove, missioni (F2), macchina del tempo (F3 e F4),
  simbiosi, colonie enormi, vita multicellulare. Il primo parametro di ogni
  gruppo spegne la regola (0).
- I salvataggi e i campioni della versione Python (`.pkl`) non si possono
  caricare: questa usa file suoi (`.bct` e `.bcc`), in `cpp/salvataggi/`.
- Lo stesso seme dà una partita diversa da quella in Python (generatore di
  numeri a caso diverso), ma con le stesse regole.

## File

| C++ | Python | |
|---|---|---|
| `parametri.txt`, `src/parametri.def`, `src/parametri_nuovi.def`, `src/geni.def`, `src/tratti.def`, `src/config.*` | `config.py` | regole, geni, valori iniziali |
| `src/genome.*` | `genome.py` | geni e cervello |
| `src/bacterium.*` | `bacterium.py` | il singolo batterio |
| `src/environment.*` | `environment.py` | campi chimici, albero delle specie |
| `src/biology.*`, `src/migliorie.def` | `biology.py` | biologia reale, elenco delle 200 regole |
| `src/natura.*` | `natura.py` | secondo blocco di biologia |
| `src/colonies.*`, `src/predators.*` | `colonies.py`, `predators.py` | colonie, protozoi |
| `src/world.*` | `world.py` | il mondo e il ciclo di ogni tick |
| `src/elastic.*` | | cibo elastico: granuli spostati da chi passa |
| `src/terrain.*` | | fango, gel, rocce e cunicoli |
| `src/currents.*` | | acqua che si muove: correnti, vortici, scie |
| `src/missions.*` | | missioni |
| `src/timeline.*` | | macchina del tempo |
| `src/symbiosis.*` | | nutrienti scambiati tra specie |
| `src/multicell.*` | | corpi di cellule legate |
| `src/parallel.*` | | lavoro diviso tra i core |
| `src/tools.*` | `tools.py` | salvataggi, CSV, modalità veloce, arena |
| `src/canvas.*`, `src/render.*` | `render.py` | figure e disegno |
| `src/microscope.cpp` | | campo chiaro, contrasto di fase, fluorescenza |
| `src/dashboard.*`, `src/sounds.*`, `src/main.cpp` | `dashboard.py`, `sounds.py`, `main.py` | dashboard, suoni, finestra |
| `src/rng.h`, `src/util.h` | | numeri a caso e piccoli attrezzi |

## Prove

```bash
./compila.sh -DPROVE=ON
python3 prove/parametri.py                    # stessi valori delle regole
python3 prove/confronto.py 21 200 --misto     # stessa partita, numero per numero
python3 prove/confronto_foto.py 7 180 /tmp/foto --misto    # stesse schermate
build/prova_salvataggio 5 100                # salvare, caricare, arena
build/prova_cibo /tmp/film                    # cibo elastico, con i fotogrammi
build/prova_onnivori                          # onnivori
build/prova_corpi                             # terreno, forme, corpi morbidi
build/prova_acqua                             # correnti e scie
build/prova_missioni 1                        # missioni, con e senza interventi
build/prova_tempo 5 2300                      # macchina del tempo: futuri identici e diversi
build/prova_simbiosi                          # nutrienti, carenza, partner
build/prova_multicellulare                    # corpi, compiti, gemme
```

`confronto.py` mette in Python il generatore di numeri a caso del C++: così le due
versioni devono giocare la stessa identica partita, con le regole nate solo in C++
spente (`NEW_RULES`). Serve a controllare di non aver rotto il resto: una regola
nuova va aggiunta a `NEW_RULES` (come si spegne) e a `ONLY_CPP` in `parametri.py`.
