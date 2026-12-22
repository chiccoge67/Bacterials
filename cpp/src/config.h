// REGOLE DELLA SIMULAZIONE: tutti i parametri, in un solo posto (namespace C).
//
// I valori iniziali stanno in parametri.def e geni.def. All'avvio il programma
// legge parametri.txt (accanto all'eseguibile o nella cartella di lavoro) e
// cambia i valori scritti lì: così si provano regole nuove SENZA ricompilare.
//
// Tutti i parametri sono double, anche quelli interi: in questo modo una
// divisione tra parametri non viene mai troncata per sbaglio. Dove serve un
// intero (moduli, indici) si usa I(C::NOME).
#pragma once
#include <array>
#include <string>
#include <vector>

namespace C {
#define S(titolo)
#define N(testo)
#define D(nome, valore, descr) extern double nome;
#define I(nome, valore, descr) extern double nome;
#define A(nome, quanti, descr, ...) extern double nome[quanti];
#include "parametri.def"
#undef S
#undef N
#undef D
#undef I
#undef A

// Misure fisse del cervello: danno la dimensione alle matrici, quindi per
// cambiarle bisogna ricompilare.
constexpr int EYE_RAYS = 8;           // raggi degli occhi (uno ogni 45°)
constexpr int MEM_CELLS = 2;          // celle di memoria a lungo termine
constexpr int BRAIN_MAX_HIDDEN = 10;  // massimo di neuroni nascosti

// Cartelle dei file prodotti dal programma
extern const char *SAVE_DIR, *EXPORT_DIR, *CHAMPION_DIR;

extern const std::vector<std::string> COLONY_NAMES;
extern const std::array<const char *, 3> FOOD_KINDS;   // tipi di cibo
}  // namespace C

inline int I(double v) { return static_cast<int>(v); }

// --- GENI ------------------------------------------------------------------
enum Gene {
#define G(nome, lo, hi, medio, descr) G_##nome,
#include "geni.def"
#undef G
    N_GENES
};
struct GeneInfo {
    const char *name;
    double lo, hi, mean;
    const char *descr;
};
extern GeneInfo GENES[N_GENES];
int gene_index(const std::string &name);   // -1 se non esiste

// --- TRATTI (caratteri ereditari nati solo nel C++) ---------------------------
enum Trait {
#define T(nome, lo, hi, medio, acceso, descr) T_##nome,
#include "tratti.def"
#undef T
    N_TRAITS
};
struct TraitInfo {
    const char *name;
    double lo, hi, mean;
    const double *on;                      // il parametro che accende la sua regola
    const char *descr;
};
extern const TraitInfo TRAITS[N_TRAITS];

// SPECIALITÀ delle colonie: nome -> gene che la definisce
struct Specialty {
    const char *name;
    Gene gene;
    bool always;     // sempre presente all'inizio
};
extern const std::vector<Specialty> SPECIALTIES;
extern const std::vector<Gene> COSTLY_GENES;   // rendono più cara la divisione
extern const std::vector<Gene> HGT_GENES;      // possono passare da un batterio all'altro
extern const std::vector<Gene> SPECIES_GENES;  // usati per la distanza tra specie (tutti meno il colore)

// --- Elenco dei parametri (per parametri.txt e per la dashboard) --------------
struct Param {
    enum Type { SECTION, NOTE, REAL, INTEGER, ARRAY } type;
    const char *name;
    double *value;       // nullptr per sezioni e note
    int count;
    const char *descr;
};
const std::vector<Param> &all_params();
Param const *find_param(const std::string &name);

// Legge un file di parametri. Le righe sbagliate finiscono in `errors`.
// Restituisce quanti valori sono stati letti, -1 se il file non esiste.
int load_params(const std::string &path, std::vector<std::string> &errors);
// Scrive tutti i parametri con i valori attuali e le spiegazioni.
bool write_params(const std::string &path);
