// STRUMENTI: salvataggio e caricamento, CSV, modalità veloce, campioni e arena.
#pragma once
#include <functional>

#include "world.h"

extern std::string BASE_DIR;       // cartella del programma ("" = quella di lavoro)

// Salva tutta la colonia (batteri, cervelli, ambiente, storia) in un file
// compresso. Restituisce il percorso, "" se non è riuscito.
std::string save_world(const World &w, const std::string &name = "");
// Carica un salvataggio nel mondo dato. false (e il motivo in `error`) se il file
// non va bene: in quel caso il mondo resta com'era.
bool load_world(std::unique_ptr<World> &w, const std::string &path, std::string &error);
// Lo stesso, ma in memoria (macchina del tempo): il mondo in un blocco di byte, e il
// blocco compresso e di nuovo intero
std::vector<char> pack_world(const World &w);
bool unpack_world(std::unique_ptr<World> &w, const std::vector<char> &raw, std::string &error);
std::vector<char> squeeze(const std::vector<char> &raw);
bool unsqueeze(const std::vector<char> &packed, std::vector<char> &raw);
std::vector<std::string> list_saves();     // dal più recente al più vecchio

// Scrive due CSV (separatore ';', virgola decimale, per Excel in italiano):
// storico_*.csv (andamento nel tempo) e genomi_*.csv (un batterio per riga)
std::vector<std::string> export_csv(const World &w);

// Fa correre la simulazione senza finestra, il più veloce possibile
int run_fast(int ticks, const std::string &load);

struct Champion {
    std::string name;
    Genome genome;
};
std::string save_champion(const Bacterium &b);     // restituisce il nome del campione
std::vector<Champion> list_champions();

struct ArenaResult {
    std::string name;
    int alive = 0, kills = 0;
    double energy = 0, points = 0;
};
// ARENA: ogni campione entra con ARENA_COPIES copie in un mondo nuovo. Vince chi
// dopo ARENA_TICKS tick ha più discendenti vivi (poi energia e prede).
std::vector<ArenaResult> run_arena(const std::vector<Champion> &champions,
                                   const std::function<void(double)> &progress = nullptr);

std::string time_stamp();
std::string join_path(const std::string &a, const std::string &b);
bool make_folder(const std::string &path);
