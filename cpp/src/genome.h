// GENOMA: i geni numerici (tratti fisici) + i pesi del cervello (AI).
#pragma once
#include <memory>

#include "config.h"

// Ingressi del cervello (sensi del batterio)
enum Input {
    IN_FOOD,          // nutriente nella cella dove si trova
    IN_FOOD_AHEAD,    // differenza di nutriente davanti rispetto a qui
    IN_FOOD_LEFT,     // differenza a sinistra (45°)
    IN_FOOD_RIGHT,    // differenza a destra (45°)
    IN_ENERGY,        // riserva di energia (normalizzata)
    IN_CROWD,         // quanti vicini ha intorno
    IN_SIZE,          // quanto è vicino alla taglia di divisione
    IN_DANGER,        // odore di predatori intorno
    IN_DANGER_SIDE,   // predatori più a destra (+) o a sinistra (-)
    IN_BIAS,          // costante 1
    IN_TREND,         // MEMORIA: il cibo qui è aumentato (+) o diminuito (-)
    IN_MEM_A,         // MEMORIA: il neurone nascosto 5 al tick prima
    IN_MEM_B,         // MEMORIA: il neurone nascosto 6 al tick prima
    IN_EYE0,          // OCCHI: 8 raggi (davanti, poi in senso orario). Valore =
                      // vicinanza (0..1) × codice del tipo visto
    IN_HEARD = IN_EYE0 + C::EYE_RAYS,   // LINGUAGGIO: voce media dei vicini
    IN_HEARD_SIDE,    // LINGUAGGIO: da che parte arriva la voce più forte (+ destra)
    IN_SURPRISE,      // PREVISIONE: quanto il mondo lo sta sorprendendo
    IN_HUNGER,        // ORMONI (lenti)
    IN_FEAR,
    IN_SATIETY,
    IN_CELL0,         // CERVELLO RICORRENTE: celle di memoria a lungo termine
    N_IN = IN_CELL0 + C::MEM_CELLS
};
// Nota: per un predatore i sensi del cibo misurano l'odore delle PREDE. Così
// lo stesso istinto "vai verso il cibo" diventa "insegui le prede".
enum Output { OUT_TURN, OUT_THRUST, OUT_SPRINT, OUT_VOICE, N_OUT };
extern const char *const INPUT_NAMES[N_IN];
extern const char *const OUTPUT_NAMES[N_OUT];

constexpr int N_HID = C::BRAIN_MAX_HIDDEN;
constexpr int N_BASE_IN = IN_EYE0;                 // i sensi di base, sempre collegati all'inizio
constexpr int N_PRED = 3;
constexpr int PREDICT[N_PRED] = {IN_FOOD, IN_DANGER, IN_CROWD};   // sensi che prova a prevedere
constexpr int MEM_NEURONS[2] = {4, 5};             // neuroni che "ricorda" al tick dopo
constexpr int PROTECTED = 4;                       // i neuroni 0-3 (istinto) non si tolgono mai

using Trace = std::array<std::array<double, N_HID>, N_OUT>;   // variazione provata × neurone

// Rete neurale minuscola (ingressi -> nascosto tanh -> uscite) con FORMA
// variabile: alcuni neuroni possono essere spenti e ogni connessione
// ingresso->nascosto può esistere o no. Le mutazioni cambiano pesi,
// connessioni e numero di neuroni (stile NEAT).
struct Brain {
    double w1[N_HID][N_IN];            // ingressi -> nascosti
    double w2[N_OUT][N_HID];           // nascosti -> uscite
    double w3[N_PRED][N_HID];          // PREVISIONE: nascosti -> sensi futuri
    double wc[C::MEM_CELLS][N_IN];     // CELLE DI MEMORIA: valore candidato
    double wf[C::MEM_CELLS][N_IN];     // CELLE DI MEMORIA: porta dell'oblio
    double att[C::EYE_RAYS];           // ATTENZIONE: preferenze per i raggi
    double w2_born[N_OUT][N_HID];      // i pesi con cui è nato (il resto è CULTURA)
    bool active[N_HID];
    bool conn[N_HID][N_IN];
    // pesi effettivi: solo connessioni esistenti e neuroni accesi
    double e1[N_HID][N_IN];
    double e2[N_OUT][N_HID];
    int size = 0;                      // connessioni attive (costano energia)

    static Brain founder();            // istinto iniziale + rumore casuale
    Brain mutated() const;
    void refresh();
    int neurons() const;

    // APPRENDIMENTO: rafforza le variazioni provate che hanno reso
    void learn(const Trace &trace, double reward);
    // CULTURA: un allievo prende parte del sapere di un maestro
    void learn_from(const Brain &teacher, double rate);
    // IMITAZIONE: si avvicina ai pesi di un altro cervello
    void imitate(const Brain &other, double rate);
    // INCROCIO: il cervello dell'ibrido è a metà tra i due genitori
    void blend(const Brain &other);
    double culture() const;            // quanto ha imparato in vita (media dei pesi)

private:
    void refresh_outputs();
};

// Risultato di un pensiero
struct Thought {
    double out[N_OUT];                 // rotazione, spinta, scatto, voce
    double hidden[N_HID];
    double cells[C::MEM_CELLS];
    int focus;                         // raggio su cui si concentra l'attenzione
};
// Fa pensare un cervello. x viene modificato: gli occhi sono pesati
// dall'ATTENZIONE. noise = variazioni di prova sulle uscite (apprendimento).
void think(const Brain &br, double (&x)[N_IN], const double (&noise)[N_OUT], Thought &t);

struct Genome {
    std::array<double, N_GENES> genes{};
    Brain brain;
    bool predator = false;
    bool cannibal = false;             // solo un carnivoro può essere cannibale
    bool omnivore = false;             // carnivoro che senza prede mangia anche vegetale
    std::array<double, N_TRAITS> traits;   // (ultimo campo: i salvataggi vecchi non ce l'hanno)
    Genome();

    double operator[](Gene g) const { return genes[g]; }
    double operator[](Trait t) const { return traits[t]; }
    static Genome founder();
    // Copia con mutazioni casuali (usata alla divisione). starving = la madre
    // si divide in una zona senza cibo; hard_times = carnivori senza prede.
    Genome mutated(bool starving = false, bool hard_times = false, double rate = 1.0) const;
};
using GenomePtr = std::shared_ptr<Genome>;
