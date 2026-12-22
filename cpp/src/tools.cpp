#include "tools.h"

#include <zlib.h>

#include <chrono>
#include <cstddef>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <type_traits>
#include <unordered_map>

namespace fs = std::filesystem;

std::string BASE_DIR;

std::string time_stamp() {
    char buf[32];
    std::time_t t = std::time(nullptr);
    std::strftime(buf, sizeof buf, "%Y%m%d_%H%M%S", std::localtime(&t));
    return buf;
}
std::string join_path(const std::string &a, const std::string &b) { return a.empty() ? b : (fs::path(a) / b).string(); }
bool make_folder(const std::string &path) {
    std::error_code e;
    fs::create_directories(path, e);
    return fs::is_directory(path, e);
}
static std::vector<std::string> files_by_date(const std::string &folder, const std::string &ext) {
    std::vector<std::pair<fs::file_time_type, std::string>> found;
    std::error_code e;
    for (fs::directory_iterator it(folder, e), end; !e && it != end; it.increment(e))
        if (it->path().extension() == ext) found.emplace_back(fs::last_write_time(it->path(), e), it->path().string());
    std::sort(found.begin(), found.end());
    std::vector<std::string> out;
    for (auto &f : found) out.push_back(f.second);
    return out;
}

// --- 1) SALVATAGGIO E CARICAMENTO --------------------------------------------------

// Versione dei file: aumenta quando si aggiungono campi in fondo (vedi save_fields)
static constexpr int SAVE_VERSION = 6;

// Il genoma senza i tratti, che si salvano uno per uno perché possono aumentare
static constexpr size_t GENOME_CORE = offsetof(Genome, traits);

// ARCHIVIO: la stessa funzione serve per scrivere e per leggere. ar(x) scrive x nel
// buffer quando si salva e lo legge dal buffer quando si carica.
class Archive {
public:
    bool loading = false;
    int version = SAVE_VERSION;                            // versione del file che si legge
    std::vector<char> buf;
    size_t pos = 0;
    std::vector<std::shared_ptr<Body>> bodies;             // batteri e cadaveri, con il loro numero
    std::unordered_map<const Body *, int> body_index;
    std::unordered_map<const Genome *, int> genome_index;
    std::vector<GenomePtr> genomes;

    void raw(void *p, size_t n) {
        if (!n) return;
        if (loading) {
            if (n > buf.size() - pos) throw std::runtime_error("il file è incompleto");
            std::memcpy(p, buf.data() + pos, n);
            pos += n;
        } else buf.insert(buf.end(), static_cast<char *>(p), static_cast<char *>(p) + n);
    }
    template <class T> void operator()(T &v) {
        static_assert(std::is_trivially_copyable<T>::value && !std::is_pointer<T>::value, "tipo da salvare a mano");
        raw(&v, sizeof v);
    }
    template <class T, class U, class... R> void operator()(T &a, U &b, R &...rest) {
        (*this)(a);
        (*this)(b, rest...);
    }
    size_t count(size_t n) {
        uint64_t k = n;
        raw(&k, sizeof k);
        if (loading && k > buf.size()) throw std::runtime_error("il file è rovinato");
        return static_cast<size_t>(k);
    }
    void operator()(std::string &s) {
        s.resize(count(s.size()));
        raw(&s[0], s.size());
    }
    template <class A, class B> void operator()(std::pair<A, B> &p) { (*this)(p.first, p.second); }
    template <class T> void operator()(std::vector<T> &v) {
        v.resize(count(v.size()));
        if constexpr (std::is_trivially_copyable<T>::value) raw(v.data(), v.size() * sizeof(T));
        else
            for (T &x : v) (*this)(x);
    }
    template <class T> void operator()(std::deque<T> &v) {
        v.resize(count(v.size()));
        for (T &x : v) (*this)(x);
    }
    template <class K, class V> void operator()(std::map<K, V> &m) {
        std::vector<std::pair<K, V>> items;
        if (!loading) items.assign(m.begin(), m.end());
        (*this)(items);
        if (loading) m = std::map<K, V>(items.begin(), items.end());
    }
    // le griglie devono avere già la misura giusta
    template <class T> void operator()(Grid<T> &g) {
        const int w = g.w, h = g.h;
        (*this)(g.w, g.h);
        if (loading && (w != g.w || h != g.h)) {
            g.w = w;
            g.h = h;
            throw std::runtime_error("il campo ha un'altra misura (parametri.txt è cambiato?)");
        }
        raw(g.a.data(), g.a.size() * sizeof(T));
    }
    void operator()(Counter &c) { (*this)(c.items); }
    void operator()(HistoryRow &r) {
        (*this)(r.tick, r.has_regions, r.regions);
        (*this)(r.values);
    }
    void operator()(Colony &c) {
        (*this)(c.name, c.label, c.history);
        (*this)(c.id, c.hue, c.born, c.parents, c.alive, c.veg, c.carn, c.peak, c.total, c.extinct, c.cx, c.cy, c.energy);
    }
    void operator()(Oasis &o) {
        (*this)(o.x, o.y, o.r, o.kind, o.i0, o.j0, o.i1, o.j1);
        if (loading) o.profile = Field(std::max(o.i1 - o.i0, 0), std::max(o.j1 - o.j0, 0));
        (*this)(o.profile);
        (*this)(o.capacity, o.fill, o.mature, o.bacteria, o.carn);
    }
    void genome(Genome &g) {
        raw(&g, GENOME_CORE);
        if (loading && version < 3) g.omnivore = false;    // prima al suo posto c'era spazio vuoto
        if (version < 4) return;                           // (prima della versione 4 non c'erano tratti)
        int n = N_TRAITS;                                  // quelli nati dopo restano al valore medio
        (*this)(n);
        for (int t = 0; t < n; t++) {
            double v = t < N_TRAITS ? g.traits[t] : 0;
            (*this)(v);
            if (loading && t < N_TRAITS) g.traits[t] = v;
        }
    }
    // un genoma condiviso (da un incrocio) resta condiviso
    void operator()(GenomePtr &g) {
        int k = -1;
        if (g) {
            auto it = genome_index.find(g.get());
            k = it != genome_index.end() ? it->second : static_cast<int>(genomes.size());
        }
        (*this)(k);
        if (k < 0) {
            g = nullptr;
            return;
        }
        if (k > static_cast<int>(genomes.size())) throw std::runtime_error("il file è rovinato");
        if (k == static_cast<int>(genomes.size())) {
            if (loading) g = std::make_shared<Genome>();
            genomes.push_back(g);
            genome_index[g.get()] = k;
            genome(*g);
        } else g = genomes[k];
    }
    // puntatori ad altri batteri o cadaveri: si salva il loro numero
    template <class T> void ref(T *&p) {
        int k = -1;
        if (!loading && p) {
            auto it = body_index.find(p);
            if (it != body_index.end()) k = it->second;
        }
        (*this)(k);
        if (loading) p = k >= 0 && k < static_cast<int>(bodies.size()) ? dynamic_cast<T *>(bodies[k].get()) : nullptr;
    }
    template <class T> void shared_ref(std::shared_ptr<T> &p) {
        T *q = p.get();
        ref(q);
        if (loading) p = q ? std::dynamic_pointer_cast<T>(bodies[body_index.at(q)]) : nullptr;
    }
    void add_body(const std::shared_ptr<Body> &b) {
        if (b && body_index.emplace(b.get(), static_cast<int>(bodies.size())).second) bodies.push_back(b);
    }
};

static void body_fields(Archive &ar, Body &b) { ar(b.x, b.y, b.vx, b.vy, b.radius, b.heading, b.energy); }

static void bacterium_fields(Archive &ar, Bacterium &b) {
    static_assert(std::is_standard_layout<Genome>::value, "il genoma si salva in un colpo solo");
    body_fields(ar, b);
    ar(b.genome);
    ar(b.cause, b.trust, b.diary, b.episodes, b.allies, b.seen);
    ar(b.id, b.age, b.generation, b.cooldown, b.alive, b.neighbors, b.last_turn, b.last_thrust, b.last_sprint, b.resting,
       b.digest, b.kills, b.bumped, b.threat_d2, b.alarm, b.alarm_x, b.alarm_y, b.alarm_hops, b.alarm_origin,
       b.alarm_check, b.water, b.drinking, b.dormant, b.spore, b.spore_age, b.env_stress, b.quorum, b.settle, b.biofilm,
       b.infected, b.hgt, b.species, b.mem, b.food_prev, b.food_trend, b.food_mem, b.water_mem);
    ar(b.has_trace, b.trace, b.learn_energy, b.learn_base, b.explore, b.explore_dir, b.liar, b.aim, b.has_last, b.last_x,
       b.last_h, b.target_d2, b.alt_d2, b.hops, b.pack, b.eyes, b.eye_kind, b.voice, b.heard, b.heard_side, b.has_pred,
       b.pred, b.h_prev, b.surprise, b.hunger, b.fear, b.satiety, b.yield_t, b.contest_t, b.feign, b.trap, b.lurking,
       b.plan, b.plan_tick, b.team, b.favored, b.cells, b.focus, b.role, b.playing, b.taste, b.pref, b.colony, b.hybrid,
       b.hybrid_far, b.river_in, b.drowning, b.crossed, b.river_skill, b.venture, b.hunt_t, b.hunt_x, b.hunt_y);
    ar(b.bio_metab, b.bio_grow, b.bio_speed, b.bio_yield, b.bio_q, b.bio_divsize, b.has_bias, b.bias_x, b.bias_y,
       b.persister, b.pole_age, b.filament, b.reserve, b.last_kind, b.diauxie, b.fatigue, b.crispr, b.heat_shock, b.uv,
       b.swarmer, b.exo, b.enzyme_temp, b.fermented, b.stressed, b.iron_f, b.dry_k, b.has_acclim, b.acclim, b.temp_shift,
       b.cold_shock, b.starve_t, b.rpos, b.prophage, b.bdello, b.fruit, b.res_k, b.germ_k, b.vis2, b.eye_r2, b.hear_r2,
       b.heard_sum, b.heard_side_sum, b.heard_n);
    if (ar.version >= 3) ar(b.grazing, b.meat);
    if (ar.version >= 4) ar(b.soft, b.soft_v, b.wobbling, b.pinch);
    if (ar.version >= 5) ar(b.ground);
    if (ar.version >= 6) ar(b.supply, b.nourished, b.body, b.body_size, b.soma);
    bool mate = b.mate.has_value();
    ar(mate);
    if (mate) {
        if (!b.mate) b.mate.emplace();
        ar(b.mate->genome);
        ar(b.mate->colony, b.mate->species);
    }
}

static void bacterium_refs(Archive &ar, Bacterium &b) {
    ar.ref(b.threat);
    ar.ref(b.alarm_from);
    ar.ref(b.target);
    ar.ref(b.alt);
    ar.ref(b.shared);
    ar.ref(b.informer);
    size_t n = ar.count(b.crowd.size());
    b.crowd.resize(n);
    for (Bacterium *&o : b.crowd) ar.ref(o);
    if (ar.loading) b.crowd.erase(std::remove(b.crowd.begin(), b.crowd.end(), nullptr), b.crowd.end());
}

// Tutti i batteri e i cadaveri raggiungibili dal mondo, vivi o appena morti
static void save_bodies(Archive &ar) {
    size_t n = ar.count(ar.bodies.size());
    for (size_t k = 0; k < n; k++) {
        bool corpse = !ar.loading && ar.bodies[k]->corpse;
        ar(corpse);
        if (ar.loading) {
            if (corpse) ar.add_body(std::make_shared<Corpse>());
            else ar.add_body(std::make_shared<Bacterium>(Bacterium::Empty{}));
        }
        if (corpse) {
            Corpse &c = static_cast<Corpse &>(*ar.bodies[k]);
            body_fields(ar, c);
            ar(c.energy0, c.ticks, c.genes);
        } else bacterium_fields(ar, static_cast<Bacterium &>(*ar.bodies[k]));
    }
    for (auto &b : ar.bodies)
        if (!b->corpse) bacterium_refs(ar, static_cast<Bacterium &>(*b));
}

template <class T> static void body_list(Archive &ar, std::vector<std::shared_ptr<T>> &v) {
    v.resize(ar.count(v.size()));
    for (auto &p : v) {
        ar.shared_ref(p);
        if (!p) throw std::runtime_error("il file è rovinato");
    }
}

// Colonne dello storico: dalla versione 4 il file dice i loro nomi, così quelle nate
// dopo il salvataggio si riempiono di zeri
static void history_names(Archive &ar, World &w) {
    std::vector<std::string> names = history_columns();
    if (ar.version >= 4) ar(names);
    else {
        names.clear();                                     // l'elenco com'era allora
        for (const std::string &n : history_columns()) {
            bool then = n.rfind("tratto_", 0) != 0 && (ar.version >= 3 || n != "onnivori");
            for (const char *later : {"sfere", "bastoncini", "bastoncini_lunghi", "spirali", "nei_cunicoli", "nella_corrente", "dipendenti", "in_simbiosi", "multicellulari",
                                      "organismi", "corpo_max"})
                then = then && n != later;
            if (then) names.push_back(n);
        }
    }
    if (!ar.loading || names == history_columns()) return;
    std::vector<int> from;
    for (const std::string &n : history_columns()) {
        auto it = std::find(names.begin(), names.end(), n);
        from.push_back(it == names.end() ? -1 : static_cast<int>(it - names.begin()));
    }
    for (HistoryRow &r : w.history_full) {
        if (r.values.size() != names.size()) throw std::runtime_error("il file è rovinato");
        std::vector<float> v;
        for (int k : from) v.push_back(k < 0 ? 0.0f : r.values[k]);
        r.values = std::move(v);
    }
}

void save_fields(Archive &ar, World &w) {
    ar(rng, Bacterium::next_id, Protozoan::next_id);
    if (!ar.loading) {
        for (auto &b : w.bacteria) ar.add_body(b);
        for (auto &c : w.corpses) ar.add_body(c);
        for (auto &g : w.graveyard)
            for (auto &b : g) ar.add_body(b);
        for (auto &p : w.protozoa.list) ar.add_body(p.guest);
    }
    save_bodies(ar);
    body_list(ar, w.bacteria);
    body_list(ar, w.corpses);
    w.graveyard.resize(ar.count(w.graveyard.size()));
    for (auto &g : w.graveyard) body_list(ar, g);
    w.carnivores.resize(ar.count(w.carnivores.size()));
    for (Bacterium *&c : w.carnivores) ar.ref(c);
    if (ar.loading)
        w.carnivores.erase(std::remove(w.carnivores.begin(), w.carnivores.end(), nullptr), w.carnivores.end());
    // terreno
    ar(w.tick);
    ar(w.food);
    ar(w.food_kind);
    ar(w.walls);
    ar(w.river);
    ar(w.flow);
    ar(w.river_cells, w.river_lines, w.oases, w.clusters, w.homes, w.ponds, w.ponds_base);
    ar(w.has_rivers, w.has_walls, w.regions, w.walls_version, w.oases_dried, w.walls_dirty);
    ar(w.prey_scent);
    ar(w.danger_scent);
    ar(w.cannibal_scent);
    ar(w.smell_dx);
    ar(w.smell_dy);
    ar(w.oasis_info, w.built, w.farms);
    // campi chimici
    Environment &e = w.env;
    for (Field *f : {&e.chemo, &e.signal, &e.toxin, &e.waste, &e.waste_new, &e.phage, &e.temp_base, &e.temp, &e.ph_base,
                     &e.ph})
        ar(*f);
    ar(e.hgt, e.infections, e.transductions, e.crispr_new, e.next_outbreak);
    ar(e.transduce);
    Biology &b = w.bio;
    for (Field *f : {&b.oxygen, &b.acetate, &b.iron, &b.siderophore, &b.necromone, &b.exo[0], &b.exo[1]}) ar(*f);
    ar(b.river_cells);
    ar(b.light, b.season, b.frozen, b.dawn, b.noon);
    ar(b.counts);
    Natura &n = w.natura;
    for (Field *f : {&n.nitrogen, &n.moisture, &n.moist_now, &n.wet, &n.salt, &n.salt_base, &n.sulfur, &n.quench_max})
        ar(*f);
    ar(n.quench_col);
    ar(n.bdellos, n.counts, n.news, n.sp_frac);
    ar(n.bdello_next, n.wind_dir, n.wind_season, n.shannon);
    std::vector<int> crossed(n.crossed_cols.begin(), n.crossed_cols.end());
    ar(crossed);
    if (ar.loading) n.crossed_cols = {crossed.begin(), crossed.end()};
    n.records.resize(ar.count(n.records.size()));
    for (auto &r : n.records) {
        std::string name = ar.loading ? "" : r.name;
        ar(name);
        ar(r.value, r.id, r.tick);
        for (const char *known : Natura::RECORD_NAMES)
            if (name == known) r.name = known;
        if (!r.name) throw std::runtime_error("il file è rovinato");
    }
    // colonie, protozoi, specie
    Colonies &c = w.colonies;
    ar(c.list);
    const size_t fields = c.list.size();
    if (ar.loading) c.field.assign(fields, Field(e.ew, e.eh));
    for (Field &f : c.field) ar(f);
    ar(c.rel, c.hostility, c.grace, c.log);
    ar(c.threat, c.hybrids, c.conjugations, c.alliances_made, c.wars, c.bacteriocin_kills);
    Protozoa &p = w.protozoa;
    p.list.resize(ar.count(p.list.size()));
    for (Protozoan &q : p.list) {
        ar(q.id, q.x, q.y, q.vx, q.vy, q.heading, q.energy, q.age, q.digest, q.alive, q.infected, q.eaten, q.phase, q.hit,
           q.goal, q.cyst, q.speed_k, q.small_k);
        ar.shared_ref(q.guest);
    }
    ar(p.arrived, p.killed_by_hunters, p.bacteria_eaten, p.next_arrival);
    ar(w.tree.list);
    // conti
    ar(w.move_scale, w.regrow_mult, w.water_mult, w.regrow_season, w.event, w.event_ticks, w.event_start, w.arena);
    ar(w.event_log, w.deaths);
    ar(w.sound_events, w.births, w.corpses_eaten, w.cannibalized, w.fights, w.yields, w.unmasked, w.feigns, w.traps,
       w.walls_built, w.farms_sown, w.trades, w.river_crossings, w.teachings, w.false_alarms, w.imitations,
       w.predators_born, w.kin_shared, w.iq, w.iq_food, w.iq_parts, w.iq_base, w.has_iq_base, w.has_iq_mark, w.iq_mark);
    ar(w.history, w.history_full);
    // cibo elastico (dalla versione 2: nei salvataggi più vecchi il cibo è tutto al suo posto)
    if (ar.version >= 2) {
        ar(w.elastic.shift);
        ar(w.elastic.moving);
    }
    // onnivori (dalla versione 3: nei salvataggi più vecchi arrivano poco dopo)
    if (ar.version >= 3) ar(w.omni_next);
    else w.omni_next = w.tick + I(C::OMNI_FIRST);
    // dalla versione 4: terreno vario (nei salvataggi più vecchi è tutto uguale)
    if (ar.version >= 4) {
        ar(w.terrain.kind);
        ar(w.terrain.patches);
        ar(w.terrain.any);
    } else w.terrain.clear();
    // dalla versione 5: acqua che si muove (nei salvataggi più vecchi parte da ferma)
    if (ar.version >= 5) {
        ar(w.currents.u);
        ar(w.currents.v);
        ar(w.currents.p);
        ar(w.currents.eddies);
        ar(w.currents.grains, w.elastic.gliding);
        Missions &m = w.missions;
        ar(m.state, m.id, m.began, m.moves, m.subject, m.held, m.base);
        m.id = clampi(m.id, 0, static_cast<int>(MISSIONS.size()) - 1);
    }
    // dalla versione 6: simbiosi (nei salvataggi più vecchi tutti fabbricano tutto)
    if (ar.version >= 6) {
        for (Field &f : w.symbiosis.pool) ar(f);
        ar(w.symbiosis.lost, w.symbiosis.trades);
        ar(w.symbiosis.bonds);
        ar(w.symbiosis.pairs);
        // vita multicellulare
        Multicell &m = w.multicell;
        m.bonds.resize(ar.count(m.bonds.size()));
        for (Multicell::Bond &bond : m.bonds) {
            ar.ref(bond.a);
            ar.ref(bond.b);
        }
        m.bonds.erase(std::remove_if(m.bonds.begin(), m.bonds.end(), [](const Multicell::Bond &b) { return !b.a || !b.b; }), m.bonds.end());
        ar(m.buds, m.largest, m.announced);
        if (ar.loading) m.organisms.clear();
    } else {
        w.symbiosis.reset();
        w.multicell.reset();
    }
    history_names(ar, w);
    if (ar.loading) {
        for (int c : w.elastic.gliding)
            if (c < 0 || c >= w.food.size()) throw std::runtime_error("il file è rovinato");
        for (const auto &g : w.elastic.moving)
            if (g.cell < 0 || g.cell >= w.food.size()) throw std::runtime_error("il file è rovinato");
        w.elastic.rebuild();
    }
}

// Intestazione: chi è, versione, e le misure da cui dipende la forma dei dati
struct Header {
    char magic[16] = "BACTERIALS-CPP";
    int version = SAVE_VERSION, genes = N_GENES, inputs = N_IN, hidden = N_HID, body = static_cast<int>(GENOME_CORE);
    int columns = static_cast<int>(history_columns().size());
    // un file di una versione più vecchia va bene, uno più nuovo no
    bool can_read(const Header &o) const {
        return !std::memcmp(magic, o.magic, sizeof magic) && o.version >= 1 && o.version <= version && genes == o.genes &&
               inputs == o.inputs && hidden == o.hidden && body == o.body;
    }
};

static bool write_file(const std::string &path, Archive &ar) {
    const std::string part = path + ".parte";              // (così un salvataggio a metà non resta)
    gzFile f = gzopen(part.c_str(), "wb3");
    if (!f) return false;
    Header h;
    bool ok = gzwrite(f, &h, sizeof h) == static_cast<int>(sizeof h);
    for (size_t k = 0; ok && k < ar.buf.size(); k += 1 << 20) {
        unsigned n = static_cast<unsigned>(std::min<size_t>(1 << 20, ar.buf.size() - k));
        ok = gzwrite(f, ar.buf.data() + k, n) == static_cast<int>(n);
    }
    ok = gzclose(f) == Z_OK && ok;
    std::error_code e;
    if (ok) fs::rename(part, path, e);
    else fs::remove(part, e);
    return ok && !e;
}

static bool read_file(const std::string &path, Archive &ar, std::string &error) {
    gzFile f = gzopen(path.c_str(), "rb");
    if (!f) {
        error = "non riesco ad aprire il file";
        return false;
    }
    Header h;
    const Header ours;
    bool ok = gzread(f, &h, sizeof h) == static_cast<int>(sizeof h) && ours.can_read(h);
    if (!ok) error = "non è un salvataggio di questa versione";
    std::vector<char> chunk(1 << 20);
    int n = 0;
    while (ok && (n = gzread(f, chunk.data(), static_cast<unsigned>(chunk.size()))) > 0)
        ar.buf.insert(ar.buf.end(), chunk.begin(), chunk.begin() + n);
    if (n < 0) {
        error = "il file è rovinato";
        ok = false;
    }
    gzclose(f);
    ar.loading = true;
    ar.version = h.version;
    return ok;
}

static std::string save_folder() { return join_path(BASE_DIR, C::SAVE_DIR); }

std::string save_world(const World &w, const std::string &name) {
    if (!make_folder(save_folder())) return "";
    const std::string file = name.empty() ? fmt("colonia_%s_tick%d.bct", time_stamp().c_str(), w.tick) : name;
    Archive ar;
    save_fields(ar, const_cast<World &>(w));               // (salvando non si cambia niente)
    const std::string path = join_path(save_folder(), file);
    return write_file(path, ar) ? path : "";
}

std::vector<std::string> list_saves() {
    auto v = files_by_date(save_folder(), ".bct");
    std::reverse(v.begin(), v.end());
    return v;
}

static bool rebuild_world(std::unique_ptr<World> &w, Archive &ar, std::string &error) {
    const RngState before = rng;
    const int ids = Bacterium::next_id, proto_ids = Protozoan::next_id;
    try {
        auto fresh = std::make_unique<World>();
        save_fields(ar, *fresh);
        fresh->food_dirty = true;
        w = std::move(fresh);
        return true;
    } catch (const std::exception &e) {                    // file incompleto o di un altro mondo
        error = e.what();
        rng = before;
        Bacterium::next_id = ids;
        Protozoan::next_id = proto_ids;
        return false;
    }
}

bool load_world(std::unique_ptr<World> &w, const std::string &path, std::string &error) {
    Archive ar;
    return read_file(path, ar, error) && rebuild_world(w, ar, error);
}

std::vector<char> pack_world(const World &w) {
    static size_t last = 1 << 24;                          // (più o meno come l'ultima volta)
    Archive ar;
    ar.buf.reserve(last + last / 8);
    save_fields(ar, const_cast<World &>(w));
    last = ar.buf.size();
    return std::move(ar.buf);
}

bool unpack_world(std::unique_ptr<World> &w, const std::vector<char> &raw, std::string &error) {
    Archive ar;
    ar.buf = raw;
    ar.loading = true;
    return rebuild_world(w, ar, error);
}

std::vector<char> squeeze(const std::vector<char> &raw) {
    uLongf n = compressBound(static_cast<uLong>(raw.size()));
    const uint64_t size = raw.size();
    std::vector<char> out(sizeof size + n);
    std::memcpy(out.data(), &size, sizeof size);
    if (compress2(reinterpret_cast<Bytef *>(out.data() + sizeof size), &n, reinterpret_cast<const Bytef *>(raw.data()),
                  static_cast<uLong>(raw.size()), 1) != Z_OK)
        return {};
    out.resize(sizeof size + n);
    out.shrink_to_fit();
    return out;
}

bool unsqueeze(const std::vector<char> &packed, std::vector<char> &raw) {
    uint64_t size = 0;
    if (packed.size() <= sizeof size) return false;
    std::memcpy(&size, packed.data(), sizeof size);
    raw.resize(size);
    uLongf n = static_cast<uLongf>(size);
    return uncompress(reinterpret_cast<Bytef *>(raw.data()), &n, reinterpret_cast<const Bytef *>(packed.data() + sizeof size),
                      static_cast<uLong>(packed.size() - sizeof size)) == Z_OK && n == size;
}

// --- 8) ESPORTAZIONE CSV ---------------------------------------------------------------

// Numeri con la virgola decimale, come li vuole Excel in italiano
static std::string num(double v) {
    std::string s = fmt("%.4f", v);
    std::replace(s.begin(), s.end(), '.', ',');
    return s;
}

static const char *state_name(const Bacterium &b) {
    return b.spore ? "spora" : b.dormant ? "letargo" : b.biofilm ? "biofilm" : b.infected ? "infetto" : "attivo";
}

std::vector<std::string> export_csv(const World &w) {
    const std::string folder = join_path(BASE_DIR, C::EXPORT_DIR);
    if (!make_folder(folder)) return {};
    const std::string stamp = fmt("%s_tick%d.csv", time_stamp().c_str(), w.tick);
    std::vector<std::string> paths = {join_path(folder, "storico_" + stamp), join_path(folder, "genomi_" + stamp)};
    std::ofstream h(paths[0]);
    // colonne con la virgola; le altre sono conti interi
    auto is_real = [](const std::string &n) {
        for (const char *r : {"cibo", "neuroni_medi", "ossigeno", "luce", "diversita", "qi"})
            if (n == r) return true;
        return n.rfind("gene_", 0) == 0 || n.rfind("tratto_", 0) == 0;
    };
    bool regions = false;
    for (auto &r : w.history_full) regions |= r.has_regions;
    h << "tick";
    for (auto &n : history_columns()) h << ';' << n;
    if (regions)
        for (const char *n : REGION_NAMES) h << ';' << n;
    h << '\n';
    for (auto &r : w.history_full) {
        h << r.tick;
        for (size_t c = 0; c < r.values.size(); c++)
            h << ';' << (is_real(history_columns()[c]) ? num(r.values[c]) : fmt("%.0f", r.values[c]));
        if (regions)
            for (int n : r.regions) h << ';' << (r.has_regions ? std::to_string(n) : "");
        h << '\n';
    }
    std::ofstream g(paths[1]);
    g << "id;specie;tipo;forma;generazione;eta;energia;acqua;raggio;x;y;stato;neuroni;connessioni;prede";
    for (const GeneInfo &i : GENES) g << ';' << i.name;
    for (const TraitInfo &t : TRAITS) g << ';' << t.name;
    g << '\n';
    for (auto &p : w.bacteria) {
        const Bacterium &b = *p;
        g << b.id << ";S" << b.species << ';' << b.kind_name() << ';' << b.shape_name() << ';' << b.generation << ';' << b.age << ';'
          << num(b.energy) << ';' << num(b.water) << ';' << num(b.radius) << ';' << I(b.x) << ';' << I(b.y) << ';'
          << state_name(b) << ';' << b.genome->brain.neurons() << ';' << b.genome->brain.size << ';' << b.kills;
        for (double v : b.genome->genes) g << ';' << num(v);
        for (double v : b.genome->traits) g << ';' << num(v);
        g << '\n';
    }
    if (!h || !g) return {};
    return paths;
}

// --- 7) MODALITÀ VELOCE SENZA GRAFICA ------------------------------------------------------

int run_fast(int ticks, const std::string &load) {
    std::unique_ptr<World> w;
    if (load.empty()) w = std::make_unique<World>();
    else {
        std::string error;
        if (!load_world(w, load, error)) {
            std::fprintf(stderr, "Non posso caricare %s: %s.\n", load.c_str(), error.c_str());
            return 1;
        }
    }
    using Clock = std::chrono::steady_clock;
    auto seconds = [](Clock::duration d) { return std::chrono::duration<double>(d).count(); };
    const auto start = Clock::now();
    auto last = start;
    const int target = w->tick + ticks;
    int last_tick = w->tick;
    std::printf("BACTERIALS veloce: %d tick da tick %d\n", ticks, w->tick);
    while (w->tick < target) {
        w->step();
        if (w->tick % 500 == 0 || w->tick == target) {
            const Stats s = w->stats();
            const auto now = Clock::now();
            std::printf("tick %6d  vegetariani %4.0f  carnivori %4.0f  onnivori %3.0f  specie %3.0f  (%.0f tick/s)\n", w->tick,
                        s.vegetariani, s.carnivori, s.onnivori, s.specie_vive,
                        (w->tick - last_tick) / std::max(seconds(now - last), 1e-6));
            std::fflush(stdout);
            last = now;
            last_tick = w->tick;
        }
        if (w->bacteria.empty()) {
            std::printf("La colonia si è estinta.\n");
            break;
        }
    }
    std::printf("Fatto in %.0f s.\n", seconds(Clock::now() - start));
    const std::string saved = save_world(*w);
    std::printf(saved.empty() ? "Salvataggio non riuscito.\n" : "Salvato: %s\n", saved.c_str());
    for (auto &p : export_csv(*w)) std::printf("Esportato: %s\n", p.c_str());
    return saved.empty();
}

// --- ALLEVAMENTO E ARENA ----------------------------------------------------------------------

static std::string champion_folder() { return join_path(save_folder(), C::CHAMPION_DIR); }

std::string save_champion(const Bacterium &b) {
    if (!make_folder(champion_folder())) return "";
    std::string name = fmt("#%d %s S%d gen %d", b.id, b.kind_name(), b.species, b.generation);
    Archive ar;
    Genome g = *b.genome;
    ar(name);
    ar.genome(g);
    const std::string path = join_path(champion_folder(), fmt("campione_%s_%d.bcc", time_stamp().c_str(), b.id));
    return write_file(path, ar) ? name : "";
}

std::vector<Champion> list_champions() {
    std::vector<Champion> out;
    for (auto &path : files_by_date(champion_folder(), ".bcc")) {
        Archive ar;
        std::string error;
        Champion c;
        if (!read_file(path, ar, error)) continue;
        try {
            ar(c.name);
            ar.genome(c.genome);
            out.push_back(c);
        } catch (const std::exception &) {}                // (un file rovinato si salta)
    }
    return out;
}

std::vector<ArenaResult> run_arena(const std::vector<Champion> &champions, const std::function<void(double)> &progress) {
    if (champions.empty()) return {};
    const RngState before = rng;               // il caso della simulazione principale non cambia
    rng_seed(12345);
    std::vector<ArenaResult> res;
    {
        World w;
        w.arena = true;
        std::vector<BacteriumPtr> bs;
        auto enter = [&](GenomePtr g, int team) {
            const double a = uniform(0, TAU), d = uniform(0, 150);
            auto b = std::make_shared<Bacterium>(C::WORLD_W / 2 + std::cos(a) * d, C::WORLD_H / 2 + std::sin(a) * d,
                                                 std::move(g));
            b->team = team;
            b->species = 1;
            bs.push_back(b);
        };
        for (size_t t = 0; t < champions.size(); t++)
            for (int k = 0; k < C::ARENA_COPIES; k++)
                enter(std::make_shared<Genome>(champions[t].genome), static_cast<int>(t));
        for (int k = 0; k < C::ARENA_COPIES * 2; k++) enter(nullptr, -1);  // prede comuni, senza squadra
        w.bacteria = std::move(bs);
        for (int t = 0; t < C::ARENA_TICKS; t++) {
            w.step();
            if (progress && t % 100 == 0) progress(t / C::ARENA_TICKS);
        }
        for (size_t t = 0; t < champions.size(); t++) {
            ArenaResult r;
            r.name = champions[t].name;
            for (auto &b : w.bacteria)
                if (b->team == static_cast<int>(t)) {
                    r.alive++;
                    r.energy += b->energy;
                    r.kills += b->kills;
                }
            r.points = r.alive * 10 + r.energy / 100 + r.kills;
            res.push_back(r);
        }
    }
    rng = before;
    std::stable_sort(res.begin(), res.end(), [](auto &a, auto &b) { return a.points > b.points; });
    return res;
}
