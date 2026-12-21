# BACTERIALS in C++

La stessa simulazione della versione Python, riscritta in C++ con SDL2: stesse
regole, stesso disegno, stessi comandi, ma circa 20 volte più veloce. La
versione Python nella cartella sopra resta com'è e continua a funzionare.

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

- I salvataggi e i campioni della versione Python (`.pkl`) non si possono
  caricare: questa usa file suoi (`.bct` e `.bcc`), in `cpp/salvataggi/`.
- Lo stesso seme dà una partita diversa da quella in Python (generatore di
  numeri a caso diverso), ma con le stesse regole.

## File

| C++ | Python | |
|---|---|---|
| `parametri.txt`, `src/parametri.def`, `src/geni.def`, `src/config.*` | `config.py` | regole, geni, valori iniziali |
| `src/genome.*` | `genome.py` | geni e cervello |
| `src/bacterium.*` | `bacterium.py` | il singolo batterio |
| `src/environment.*` | `environment.py` | campi chimici, albero delle specie |
| `src/biology.*`, `src/migliorie.def` | `biology.py` | biologia reale, elenco delle 200 regole |
| `src/natura.*` | `natura.py` | secondo blocco di biologia |
| `src/colonies.*`, `src/predators.*` | `colonies.py`, `predators.py` | colonie, protozoi |
| `src/world.*` | `world.py` | il mondo e il ciclo di ogni tick |
| `src/tools.*` | `tools.py` | salvataggi, CSV, modalità veloce, arena |
| `src/canvas.*`, `src/render.*` | `render.py` | figure e disegno |
| `src/dashboard.*`, `src/sounds.*`, `src/main.cpp` | `dashboard.py`, `sounds.py`, `main.py` | dashboard, suoni, finestra |
| `src/rng.h`, `src/util.h` | | numeri a caso e piccoli attrezzi |

## Prove: le due versioni sono uguali?

```bash
./compila.sh -DPROVE=ON
python3 prove/parametri.py                    # stessi valori delle regole
python3 prove/confronto.py 21 200 --misto     # stessa partita, numero per numero
python3 prove/confronto_foto.py 7 180 /tmp/foto --misto    # stesse schermate
build/prova_salvataggio 5 100                # salvare, caricare, arena
```

`confronto.py` mette in Python il generatore di numeri a caso del C++: così le due
versioni devono giocare la stessa identica partita. **Quando si cambia una regola
va cambiata in tutte e due le versioni, e queste prove dicono se combaciano.**
