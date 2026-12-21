// Prova dei salvataggi: una partita salvata, ricaricata e continuata deve essere
// identica a quella mai interrotta. Prova anche file rovinati, campioni e arena.
//   prova_salvataggio [SEME] [TICK]
#include <cstdlib>
#include <filesystem>
#include <fstream>

#include "../src/tools.h"

static std::string trace(World &w) {
    double x = 0, y = 0, e = 0, n = 0;
    for (auto &b : w.bacteria) {
        x += b->x + b->vx;
        y += b->y + b->heading;
        e += b->energy + b->surprise + b->alarm;
        n += b->genome->brain.culture() + b->water;
    }
    return fmt("%d %llu %zu %.17g %.17g %.17g %.17g %.17g %d %zu %zu %.17g", w.tick,
               static_cast<unsigned long long>(rng.draws), w.bacteria.size(), x, y, e, n, w.food.sum(), Bacterium::next_id,
               w.protozoa.list.size(), w.natura.bdellos.size(), w.stats().qi);
}

static int check(bool ok, const char *what) {
    std::printf("%s  %s\n", ok ? "ok    " : "ERRORE", what);
    return ok ? 0 : 1;
}

int main(int argc, char **argv) {
    const uint64_t seed = argc > 1 ? std::strtoull(argv[1], nullptr, 10) : 1;
    const int ticks = argc > 2 ? std::atoi(argv[2]) : 300;
    BASE_DIR = (std::filesystem::temp_directory_path() / fmt("prova_bacterials_%llu", static_cast<unsigned long long>(seed))).string();
    C::PROTO_FIRST = 20;
    C::BDELLO_FIRST = 30;
    C::COLONY_FOUNDERS = 50;
    C::EVENT_CHANCE = 0.01;
    C::CARNIVORE_MUTATION_BASE = 0.3;
    rng_seed(seed);
    auto w = std::make_unique<World>();
    for (auto &b : w->bacteria) b->genome->predator = rnd() < 0.2;
    for (int t = 0; t < ticks; t++) w->step();
    int bad = 0;
    const std::string path = save_world(*w);
    bad += check(!path.empty(), "salvataggio scritto");
    bad += check(!list_saves().empty() && list_saves()[0] == path, "salvataggio nell'elenco");
    const std::string at_save = trace(*w);
    for (int t = 0; t < 150; t++) w->step();
    const std::string straight = trace(*w);
    std::string error;
    bad += check(load_world(w, path, error), "salvataggio caricato");
    bad += check(trace(*w) == at_save, "dopo il caricamento è tutto come al momento del salvataggio");
    for (int t = 0; t < 150; t++) w->step();
    bad += check(trace(*w) == straight, "150 tick dopo è identica alla partita mai interrotta");

    // file rovinati: il mondo non deve cambiare
    const std::string now = trace(*w), broken = path + ".rotto";
    std::filesystem::copy_file(path, broken, std::filesystem::copy_options::overwrite_existing);
    std::filesystem::resize_file(broken, std::filesystem::file_size(broken) / 2);
    auto rejected = [&](const char *what) {
        const bool ok = !load_world(w, broken, error) && trace(*w) == now;
        bad += check(ok, fmt("%s rifiutato: %s", what, error.c_str()).c_str());
    };
    rejected("file a metà");
    std::ofstream(broken) << "non sono un salvataggio";
    rejected("file estraneo");

    bad += check(export_csv(*w).size() == 2, "CSV esportati");
    save_champion(*w->bacteria.front());
    save_champion(*w->bacteria.back());
    const auto champions = list_champions();
    bad += check(champions.size() >= 2, "campioni salvati");
    C::ARENA_TICKS = 100;
    const auto res = run_arena(champions);
    bad += check(res.size() == champions.size() && trace(*w).substr(0, 40) == now.substr(0, 40), "arena, senza toccare la partita");
    for (auto &r : res) std::printf("        %s: vivi %d, punti %.1f\n", r.name.c_str(), r.alive, r.points);
    std::filesystem::remove_all(BASE_DIR);
    return bad != 0;
}
