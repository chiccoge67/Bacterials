#include "genome.h"

#include <cstring>

#include "util.h"

const char *const INPUT_NAMES[N_IN] = {
    "cibo_qui", "cibo_davanti", "cibo_sinistra", "cibo_destra", "energia", "affollamento", "dimensione",
    "pericolo_qui", "pericolo_lato", "bias", "cibo_trend", "memoria_a", "memoria_b", "occhio_davanti",
    "occhio_dx45", "occhio_destra", "occhio_dx135", "occhio_dietro", "occhio_sx135", "occhio_sinistra",
    "occhio_sx45", "voce_sentita", "voce_lato", "sorpresa", "fame", "paura", "sazieta", "cella_a", "cella_b"};
const char *const OUTPUT_NAMES[N_OUT] = {"rotazione", "spinta", "scatto", "voce"};

// --- Cervello ----------------------------------------------------------------

void Brain::refresh_outputs() {
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++) e2[k][i] = active[i] ? w2[k][i] : 0.0;
}

void Brain::refresh() {
    int on = 0, links = 0;
    for (int i = 0; i < N_HID; i++) {
        on += active[i];
        for (int j = 0; j < N_IN; j++) {
            bool yes = active[i] && conn[i][j];
            links += yes;
            e1[i][j] = yes ? w1[i][j] : 0.0;
        }
    }
    refresh_outputs();
    size = links + N_OUT * on;
}

int Brain::neurons() const {
    int n = 0;
    for (bool a : active) n += a;
    return n;
}

// Pesi iniziali: un "istinto" semplice più un po' di rumore casuale.
// L'evoluzione parte da qui e può cambiarlo.
//   - gira verso il cibo (o verso la preda, se carnivoro)
//   - nuota se qui c'è poco cibo e hai energia; se l'energia è poca rallenta,
//     se è pochissima fermati (a riposo si recupera)
//   - fermati a mangiare dove c'è tanto cibo
//   - se senti un carnivoro: scatta e gira dalla parte opposta
Brain Brain::founder() {
    Brain b;
    for (auto &row : b.w1)
        for (double &w : row) w = gauss(0, 0.3);
    for (auto &row : b.w2)
        for (double &w : row) w = gauss(0, 0.3);
    std::memset(b.w1, 0, sizeof(double) * PROTECTED * N_IN);
    // neurone 0: cibo a destra - cibo a sinistra -> rotazione
    b.w1[0][IN_FOOD_RIGHT] = 6.0;
    b.w1[0][IN_FOOD_LEFT] = -6.0;
    // neurone 1: poco cibo qui + energia sufficiente -> nuota
    b.w1[1][IN_FOOD] = -4.0;
    b.w1[1][IN_ENERGY] = 3.0;
    b.w1[1][IN_BIAS] = -0.3;
    // neurone 2: pericolo -> scatto
    b.w1[2][IN_DANGER] = 4.0;
    b.w1[2][IN_BIAS] = -1.0;
    // neurone 3: pericolo a destra -> gira a sinistra (fuga)
    b.w1[3][IN_DANGER_SIDE] = -5.0;
    // OCCHI: ciò che è buono a destra fa girare a destra, ciò che è cattivo
    // (nemico, muro) a destra fa girare a sinistra
    for (int ray : {1, 2, 3}) b.w1[3][IN_EYE0 + ray] = 1.5;
    for (int ray : {5, 6, 7}) b.w1[3][IN_EYE0 + ray] = -1.5;
    for (int k : {OUT_TURN, OUT_THRUST, OUT_SPRINT})
        for (double &w : b.w2[k]) w = 0.0;
    b.w2[OUT_TURN][0] = 2.0;
    b.w2[OUT_TURN][3] = 1.5;
    b.w2[OUT_THRUST][1] = 2.5;
    b.w2[OUT_THRUST][4] = gauss(0, 0.3);
    b.w2[OUT_SPRINT][2] = 3.0;
    b.w2[OUT_SPRINT][5] = gauss(0, 0.3);
    // la VOCE parte casuale: il suo significato lo trova l'evoluzione
    for (double &w : b.w2[OUT_VOICE]) w = gauss(0, 0.5);

    for (int i = 0; i < N_HID; i++) {
        b.active[i] = i < C::BRAIN_HIDDEN;
        for (int j = 0; j < N_IN; j++) {
            // i sensi più nuovi partono collegati solo in parte: l'evoluzione
            // aggiunge le connessioni utili
            b.conn[i][j] = j < N_BASE_IN || rnd() < 0.3;
            // i neuroni dell'istinto usano solo i loro ingressi
            if (i < PROTECTED) b.conn[i][j] = b.w1[i][j] != 0;
        }
    }
    std::memset(b.w3, 0, sizeof b.w3);
    for (auto &row : b.wc)
        for (double &w : row) w = gauss(0, 0.3);
    for (auto &row : b.wf) 
        for (double &w : row) w = gauss(0, 0.3);
    for (auto &row : b.wf) row[IN_BIAS] = 2.0;     // all'inizio ricordano a lungo
    std::memset(b.att, 0, sizeof b.att);
    std::memcpy(b.w2_born, b.w2, sizeof b.w2);
    b.refresh();
    return b;
}

// Muta una matrice di pesi: ogni peso, con una certa probabilità, cambia un po'
static void mutate_weights(double *w, int n) {
    static thread_local std::vector<unsigned char> hit;
    hit.resize(n);
    for (int k = 0; k < n; k++) hit[k] = rnd() < C::BRAIN_MUTATION_RATE;
    for (int k = 0; k < n; k++) {
        double d = gauss(0, C::BRAIN_MUTATION_STRENGTH);
        if (hit[k]) w[k] += d;
    }
}

Brain Brain::mutated() const {
    Brain c = *this;
    // CULTURA: la parte genetica muta; quella imparata passa (in parte) così com'è
    mutate_weights(&c.w1[0][0], N_HID * N_IN);
    mutate_weights(&c.w2_born[0][0], N_OUT * N_HID);
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++)
            c.w2[k][i] = c.w2_born[k][i] + C::CULTURE_KEEP * (w2[k][i] - w2_born[k][i]);
    // MUTAZIONI DI FORMA
    std::vector<int> on, off;
    for (int i = 0; i < N_HID; i++) (active[i] ? on : off).push_back(i);
    if (rnd() < C::ADD_CONN_RATE && !on.empty()) {
        int i = choice(on), j = randrange(N_IN);
        if (!c.conn[i][j]) {
            c.conn[i][j] = true;
            c.w1[i][j] = gauss(0, 1.0);
        }
    }
    if (rnd() < C::DEL_CONN_RATE && !on.empty()) {
        int i = choice(on);
        std::vector<int> js;
        for (int j = 0; j < N_IN; j++)
            if (c.conn[i][j]) js.push_back(j);
        if (js.size() > 1) c.conn[i][choice(js)] = false;
    }
    if (rnd() < C::ADD_NEURON_RATE && !off.empty()) {
        int i = choice(off);
        c.active[i] = true;
        for (bool &x : c.conn[i]) x = rnd() < 0.3;
        for (double &w : c.w1[i]) w = gauss(0, 1.0);
        for (int k = 0; k < N_OUT; k++) c.w2[k][i] = c.w2_born[k][i] = gauss(0, 0.5);
    }
    if (rnd() < C::DEL_NEURON_RATE) {
        std::vector<int> free;
        for (int i : on)
            if (i >= PROTECTED) free.push_back(i);
        if (!free.empty()) c.active[choice(free)] = false;
    }
    mutate_weights(&c.wc[0][0], C::MEM_CELLS * N_IN);
    mutate_weights(&c.wf[0][0], C::MEM_CELLS * N_IN);
    mutate_weights(c.att, C::EYE_RAYS);
    c.refresh();
    return c;
}

void Brain::learn(const Trace &trace, double reward) {
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++)
            w2[k][i] = clamp(w2[k][i] + C::LEARN_RATE * reward * trace[k][i], -8, 8);
    refresh_outputs();
}

void Brain::learn_from(const Brain &t, double rate) {
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++) {
            double theirs = t.w2[k][i] - t.w2_born[k][i], mine = w2[k][i] - w2_born[k][i];
            w2[k][i] = clamp(w2[k][i] + rate * (theirs - mine), -8, 8);
        }
    refresh_outputs();
}

void Brain::imitate(const Brain &o, double rate) {
    for (int i = 0; i < N_HID; i++)
        for (int j = 0; j < N_IN; j++) w1[i][j] += rate * (o.w1[i][j] - w1[i][j]);
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++) w2[k][i] += rate * (o.w2[k][i] - w2[k][i]);
    refresh();
}

void Brain::blend(const Brain &o) {
    imitate(o, 0.5);
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++) w2_born[k][i] = 0.5 * (w2_born[k][i] + o.w2_born[k][i]);
}

double Brain::culture() const {
    double s = 0;
    for (int k = 0; k < N_OUT; k++)
        for (int i = 0; i < N_HID; i++) s += std::fabs(w2[k][i] - w2_born[k][i]);
    return s / (N_OUT * N_HID);
}

// --- Pensare -------------------------------------------------------------------

static inline double dot(const double *w, const double *x, int n) {
    double s = 0;
    for (int k = 0; k < n; k++) s += w[k] * x[k];
    return s;
}
static inline double sigmoid(double v) { return 1.0 / (1.0 + std::exp(-v)); }

void think(const Brain &br, double (&x)[N_IN], const double (&noise)[N_OUT], Thought &t) {
    constexpr int R = C::EYE_RAYS;
    // ATTENZIONE: pesi evoluti + quello che spicca di più (media 1)
    double a[R], top = -1e300, sum = 0;
    for (int k = 0; k < R; k++) {
        a[k] = br.att[k] + C::ATTENTION_SALIENCE * std::fabs(x[IN_EYE0 + k]);
        top = std::max(top, a[k]);
    }
    for (double &v : a) sum += (v = std::exp(v - top));
    t.focus = 0;
    for (int k = 0; k < R; k++) {
        a[k] = C::ATTENTION_MIN + (1 - C::ATTENTION_MIN) * (a[k] / sum * R);
        if (a[k] > a[t.focus]) t.focus = k;
        x[IN_EYE0 + k] *= a[k];
    }
    // CELLE DI MEMORIA: la porta decide quanto tenere del passato
    for (int c = 0; c < C::MEM_CELLS; c++) {
        double cand = std::tanh(dot(br.wc[c], x, N_IN)), keep = sigmoid(dot(br.wf[c], x, N_IN));
        t.cells[c] = keep * x[IN_CELL0 + c] + (1.0 - keep) * cand;
    }
    // la rete: un neurone spento ha tutti i pesi a zero
    for (int i = 0; i < N_HID; i++) t.hidden[i] = br.active[i] ? std::tanh(dot(br.e1[i], x, N_IN)) : 0.0;
    double o[N_OUT];
    for (int k = 0; k < N_OUT; k++) o[k] = dot(br.e2[k], t.hidden, N_HID) + noise[k];
    t.out[OUT_TURN] = std::tanh(o[OUT_TURN]);                         // -1..1
    t.out[OUT_THRUST] = std::max(0.0, std::tanh(o[OUT_THRUST]));      // 0..1 (0 = fermo)
    t.out[OUT_SPRINT] = sigmoid(o[OUT_SPRINT]);                       // 0..1 (scatto)
    t.out[OUT_VOICE] = std::tanh(o[OUT_VOICE]);                       // -1..1 (voce)
}

// --- Genoma --------------------------------------------------------------------

Genome::Genome() {
    for (int t = 0; t < N_TRAITS; t++) traits[t] = TRAITS[t].mean;
}

Genome Genome::founder() {
    Genome g;
    for (int k = 0; k < N_GENES; k++) {
        const GeneInfo &i = GENES[k];
        g.genes[k] = clamp(gauss(i.mean, (i.hi - i.lo) * 0.05), i.lo, i.hi);
    }
    g.brain = Brain::founder();
    for (int t = 0; t < N_TRAITS; t++) {
        const TraitInfo &i = TRAITS[t];
        if (*i.on) g.traits[t] = clamp(gauss(i.mean, (i.hi - i.lo) * 0.05), i.lo, i.hi);
    }
    return g;
}

Genome Genome::mutated(bool starving, bool hard_times, double rate) const {
    Genome c;
    c.genes = genes;
    for (int k = 0; k < N_GENES; k++) {
        const GeneInfo &i = GENES[k];
        if (rnd() < C::MUTATION_RATE * rate) {
            double v = c.genes[k] + gauss(0, (i.hi - i.lo) * C::MUTATION_STRENGTH);
            if (k == G_hue) v = pymod(v, 1.0);
            c.genes[k] = clamp(v, i.lo, i.hi);
        }
    }
    // TRASPOSONI e DUPLICAZIONE GENICA (rari)
    if (rnd() < C::TRANSPOSON * rate) {
        Gene k = choice(SPECIES_GENES);
        c.genes[k] = GENES[k].lo;
    }
    if (rnd() < C::GENE_DUP * rate) {
        Gene k = choice(SPECIES_GENES);
        const GeneInfo &i = GENES[k];
        c.genes[k] = clamp(c.genes[k] + C::GENE_DUP_BOOST * (i.hi - i.lo), i.lo, i.hi);
    }
    c.predator = predator;
    c.cannibal = cannibal;
    c.omnivore = omnivore;
    if (omnivore) {
        // GLI ONNIVORI restano onnivori: sono una specie a sé
    } else if (predator) {
        if (rnd() < C::CARNIVORE_REVERT) c.predator = false;
        // CANNIBALI: la mutazione è più probabile quando i carnivori sono in
        // difficoltà (poche prede vegetariane intorno)
        if (cannibal) {
            if (rnd() < C::CANNIBAL_REVERT) c.cannibal = false;
        } else {
            c.cannibal = rnd() < (hard_times ? C::CANNIBAL_MUTATION_STRESS : C::CANNIBAL_MUTATION_BASE);
        }
    } else if (rnd() < (starving ? C::CARNIVORE_MUTATION_STRESS : C::CARNIVORE_MUTATION_BASE)) {
        c.predator = true;
        // il nuovo carnivoro nasce già con una dieta a caso: da subito più
        // cacciatore o più saprofago
        c.genes[G_diet] = rnd();
    }
    c.cannibal = c.cannibal && c.predator;
    c.brain = brain.mutated();
    c.traits = traits;
    for (int t = 0; t < N_TRAITS; t++) {
        const TraitInfo &i = TRAITS[t];
        if (*i.on && rnd() < C::MUTATION_RATE * rate)
            c.traits[t] = clamp(c.traits[t] + gauss(0, (i.hi - i.lo) * C::MUTATION_STRENGTH), i.lo, i.hi);
    }
    return c;
}
