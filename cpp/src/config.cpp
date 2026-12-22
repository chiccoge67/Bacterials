#include "config.h"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>

namespace C {
#define S(titolo)
#define N(testo)
#define D(nome, valore, descr) double nome = valore;
#define I(nome, valore, descr) double nome = valore;
#define A(nome, quanti, descr, ...) double nome[quanti] = {__VA_ARGS__};
#include "parametri.def"
#undef S
#undef N
#undef D
#undef I
#undef A

const char *SAVE_DIR = "salvataggi";
const char *EXPORT_DIR = "esportazioni";
const char *CHAMPION_DIR = "campioni";
const std::vector<std::string> COLONY_NAMES = {
    "Aurora", "Borea", "Cobalto", "Duna", "Ebano", "Fiordo", "Giada", "Indaco", "Lapis", "Marea",
    "Nebbia", "Opale", "Prisma", "Quarzo", "Rugiada", "Selva", "Tundra", "Vento", "Zefiro", "Ambra"};
const std::array<const char *, 3> FOOD_KINDS = {"zuccheri", "proteine", "grassi"};
}  // namespace C

GeneInfo GENES[N_GENES] = {
#define G(nome, lo, hi, medio, descr) {#nome, lo, hi, medio, descr},
#include "geni.def"
#undef G
};

const TraitInfo TRAITS[N_TRAITS] = {
#define T(nome, lo, hi, medio, acceso, descr) {#nome, lo, hi, medio, &C::acceso, descr},
#include "tratti.def"
#undef T
};

int gene_index(const std::string &name) {
    for (int g = 0; g < N_GENES; g++)
        if (name == GENES[g].name) return g;
    return -1;
}

const std::vector<Specialty> SPECIALTIES = {
    {"raccoglitrice", G_efficiency, false}, {"guerriera", G_bacteriocin, true},
    {"costruttrice", G_builder, false},     {"esploratrice", G_curiosity, false},
    {"buongustaia", G_lipase, false},       {"nuotatrice", G_swim, true},
    {"cacciatrice", G_hunter, true},        {"corazzata", G_resistance, false},
};

const std::vector<Gene> COSTLY_GENES = {G_toxin,  G_resistance, G_phage_res,   G_bacteriocin,
                                        G_hunter, G_photo,      G_siderophore, G_pigment};

static std::vector<Gene> genes_except(std::initializer_list<Gene> skip) {
    std::vector<Gene> out;
    for (int g = 0; g < N_GENES; g++) {
        bool no = false;
        for (Gene s : skip) no |= (s == g);
        if (!no) out.push_back(static_cast<Gene>(g));
    }
    return out;
}
const std::vector<Gene> HGT_GENES = genes_except({G_hue, G_diet});
const std::vector<Gene> SPECIES_GENES = genes_except({G_hue});

const std::vector<Param> &all_params() {
    static const std::vector<Param> list = {
#define S(titolo) {Param::SECTION, titolo, nullptr, 0, ""},
#define N(testo) {Param::NOTE, testo, nullptr, 0, ""},
#define D(nome, valore, descr) {Param::REAL, #nome, &C::nome, 1, descr},
#define I(nome, valore, descr) {Param::INTEGER, #nome, &C::nome, 1, descr},
#define A(nome, quanti, descr, ...) {Param::ARRAY, #nome, C::nome, quanti, descr},
#include "parametri.def"
#undef S
#undef N
#undef D
#undef I
#undef A
    };
    return list;
}

Param const *find_param(const std::string &name) {
    for (const Param &p : all_params())
        if (p.value && name == p.name) return &p;
    return nullptr;
}

static std::string trim(const std::string &s) {
    size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}

int load_params(const std::string &path, std::vector<std::string> &errors) {
    std::ifstream f(path);
    if (!f) return -1;
    std::string line;
    int read = 0, row = 0;
    while (std::getline(f, line)) {
        row++;
        line = trim(line.substr(0, line.find('#')));
        if (line.empty()) continue;
        auto bad = [&](const std::string &why) {
            errors.push_back("riga " + std::to_string(row) + ": " + why);
        };
        size_t eq = line.find('=');
        if (eq == std::string::npos) {
            bad("manca il segno =");
            continue;
        }
        std::string name = trim(line.substr(0, eq));
        std::vector<double> values;
        std::stringstream parts(line.substr(eq + 1));
        std::string part;
        bool ok = true;
        while (std::getline(parts, part, ',')) {
            part = trim(part);
            char *end = nullptr;
            double v = std::strtod(part.c_str(), &end);
            if (part.empty() || *end) ok = false;
            values.push_back(v);
        }
        if (!ok || values.empty()) {
            bad(name + ": numero non valido (i decimali si scrivono con il punto)");
            continue;
        }
        if (name.rfind("gene.", 0) == 0) {
            int g = gene_index(name.substr(5));
            if (g < 0) bad("gene sconosciuto: " + name.substr(5));
            else if (values.size() != 3) bad(name + ": servono minimo, massimo, medio");
            else if (!(values[0] < values[1])) bad(name + ": il minimo deve essere sotto il massimo");
            else {
                GENES[g].lo = values[0];
                GENES[g].hi = values[1];
                GENES[g].mean = values[2];
                read++;
            }
            continue;
        }
        const Param *p = find_param(name);
        if (!p) bad("parametro sconosciuto: " + name);
        else if (static_cast<int>(values.size()) != p->count)
            bad(name + ": servono " + std::to_string(p->count) + " numeri");
        else {
            for (int k = 0; k < p->count; k++) p->value[k] = values[k];
            read++;
        }
    }
    return read;
}

bool write_params(const std::string &path) {
    std::ofstream f(path);
    if (!f) return false;
    auto num = [](double v) {
        char buf[40];
        std::snprintf(buf, sizeof buf, "%.10g", v);
        return std::string(buf);
    };
    auto row = [&](std::string text, const char *descr) {
        if (*descr) {
            text.resize(std::max<size_t>(text.size() + 1, 36), ' ');
            text += "# " + std::string(descr);
        }
        f << text << "\n";
    };
    f << "# BACTERIALS: PARAMETRI DELLA SIMULAZIONE\n"
         "# Cambia un numero, salva e riavvia il programma: NON serve ricompilare.\n"
         "# I decimali si scrivono con il punto. Quello che segue # è un commento.\n"
         "# Se cancelli una riga (o tutto il file) valgono i valori originali.\n";
    for (const Param &p : all_params()) {
        if (p.type == Param::SECTION) f << "\n# --- " << p.name << " ---\n";
        else if (p.type == Param::NOTE) f << "# " << p.name << "\n";
        else {
            std::string v = num(p.value[0]);
            for (int k = 1; k < p.count; k++) v += ", " + num(p.value[k]);
            row(std::string(p.name) + " = " + v, p.descr);
        }
    }
    f << "\n# --- Geni: minimo, massimo, valore medio iniziale ---\n";
    for (const GeneInfo &g : GENES)
        row(std::string("gene.") + g.name + " = " + num(g.lo) + ", " + num(g.hi) + ", " + num(g.mean), g.descr);
    return static_cast<bool>(f);
}
