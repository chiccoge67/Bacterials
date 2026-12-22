// IL MONDO: terreno di coltura (nutrienti), popolazione, interazioni, statistiche.
#pragma once
#include "biology.h"
#include "colonies.h"
#include "currents.h"
#include "elastic.h"
#include "missions.h"
#include "natura.h"
#include "predators.h"
#include "multicell.h"
#include "symbiosis.h"
#include "terrain.h"

// OASI: una zona di cibo circolare. Il profilo (massimo al centro, 0 al bordo)
// dice quanto nutriente può contenere ogni cella.
struct Oasis {
    double x = 0, y = 0, r = 0;
    int kind = 0;                  // TIPO DI CIBO (zuccheri, proteine, grassi)
    int i0 = 0, j0 = 0, i1 = 0, j1 = 0;
    Field profile;
    double capacity = 0, fill = 0;
    bool mature = false;
    int bacteria = 0, carn = 0;    // quanti batteri (e carnivori) ci sono dentro
};
struct Pond {
    double x, y, r;
};

// EVENTI AMBIENTALI
enum class Event { None, Drought, IceAge, Flood, Antibiotics, Rain, Heatwave, Bloom, Metals };
const char *event_name(Event e);

// Tutti i conti mostrati nel pannello, nei grafici e nei CSV
struct Stats {
    double popolazione = 0, tick = 0, nascite = 0;
    double morti_fame = 0, morti_vecchiaia = 0, morti_predati = 0, morti_sete = 0, morti_tossine = 0,
           morti_rifiuti = 0, morti_fagi = 0, morti_batteriocine = 0, annegati = 0, non_vitali = 0;
    double vegetariani = 0, carnivori = 0, onnivori = 0, al_pascolo = 0, predatori = 0, saprofagi = 0, cannibali = 0;
    double in_allarme = 0, assetati = 0, letargo = 0, a_riposo = 0, biofilm = 0, quorum = 0, spore = 0,
           infetti = 0, esploratori = 0, vedette = 0, aggiratori = 0, falchi = 0, finti_morti = 0, appostati = 0,
           trappole = 0, con_piano = 0, parlanti = 0, giocano = 0, difensori = 0, raccoglitori = 0,
           riproduttori = 0, con_mappa = 0, persistenti = 0, filamenti = 0, sciamatori = 0, fotosintetici = 0,
           aerobi = 0, con_crispr = 0, shock_termico = 0, cacciatori = 0, nuotatori = 0, in_acqua = 0,
           bdelloplasti = 0, lisogeni = 0, gram_pos = 0, capsulati = 0, fase_stazionaria = 0;
    double geni_scambiati = 0, falsi_allarmi = 0, imitazioni = 0, dono_parenti = 0, lotte = 0, cessioni = 0,
           smascherati = 0, catture_agguato = 0, scambi = 0, lezioni = 0, muri_costruiti = 0, orti = 0,
           carnivori_mangiati = 0, cadaveri = 0, cadaveri_mangiati = 0, carnivori_nati = 0, trasduzioni = 0,
           attraversamenti = 0;
    double sorpresa_media = 0, cultura = 0, neuroni_medi = 0, connessioni_medie = 0, riserva_media = 0,
           energia_media = 0, gen_max = 0;
    double qi = -1;                // -1 = non ancora misurato
    double specie_vive = 0, specie_totali = 0, colonie_vive = 0, colonie_totali = 0, ibridi = 0, incroci = 0,
           alleanze = 0, guerre = 0;
    double protozoi = 0, protozoi_arrivati = 0, mangiati_protozoi = 0, protozoi_uccisi = 0, bdellovibrio = 0;
    double cibo = 0, ossigeno = 0, acetato = 0, luce = 0, diversita = 0, azoto = 0;
    const char *stagione = "";
    std::array<double, 3> oasi_tipo{}, gusto{};
    std::array<double, N_GENES> genes{};           // media di ogni gene
    std::array<double, N_TRAITS> traits{};         // e di ogni tratto
    double sfere = 0, bastoncini = 0, bastoncini_lunghi = 0, spirali = 0;      // FORME (vegetariani e carnivori)
    double nel_fango = 0, nel_gel = 0, nei_cunicoli = 0, in_divisione = 0;
    double nella_corrente = 0, corrente_media = 0, granuli_portati = 0;        // ACQUA
    double autonomi = 0, dipendenti = 0, in_simbiosi = 0, carenti = 0;         // SIMBIOSI
    double multicellulari = 0, organismi = 0, corpo_max = 0, soma = 0, gemme = 0;      // CORPI (da 3 cellule in su)
};

// STORICO per i grafici e i CSV: una riga ogni HISTORY_EVERY tick. Le colonne
// sono quelle di history_columns() (contatori, QI, poi "gene_..." per ogni gene).
struct HistoryRow {
    int tick = 0;
    std::vector<float> values;
    bool has_regions = false;
    std::array<int, 4> regions{};
};
const std::vector<std::string> &history_columns();
int history_column(const std::string &name);       // -1 se non esiste
extern const char *const REGION_NAMES[4];

class World {
public:
    World();
    World(const World &) = delete;
    World &operator=(const World &) = delete;
    void reset();
    void step();
    // COLONIE ENORMI (non durante le missioni, che sono misurate sulle colonie normali)
    bool huge() const { return C::BIG_COLONIES > 0 && missions.state != Missions::Running; }
    double max_bacteria() const { return huge() ? C::BIG_COLONIES : C::MAX_BACTERIA; }

    // --- letture usate dai batteri
    int cell_i(double x) const { return clampi(floordiv(x, C::FOOD_CELL), 0, gw - 1); }
    int cell_j(double y) const { return clampi(floordiv(y, C::FOOD_CELL), 0, gh - 1); }
    double food_at(double x, double y) const { return food.a[elastic.cell_under(x, y)]; }
    int kind_at(double x, double y) const { return food_kind.a[elastic.cell_under(x, y)]; }
    double taste_at(const Bacterium &b, double x, double y) const;
    double prey_at(double x, double y) const { return scent(prey_scent, x, y); }
    double danger_at(double x, double y) const { return scent(danger_scent, x, y); }
    double cannibal_at(double x, double y) const { return scent(cannibal_scent, x, y); }
    double eat(double x, double y, double amount);
    void add_food(double x, double y, double amount = C::FOOD_CLICK_AMOUNT, double radius = C::FOOD_CLICK_RADIUS);
    bool in_pond(double x, double y) const;
    bool river_at(double x, double y) const { return has_rivers && river(cell_i(x), cell_j(y)); }
    bool wall_at(double x, double y) const { return has_walls && walls(cell_i(x), cell_j(y)); }
    Point flow_at(double x, double y) const { return flow(cell_i(x), cell_j(y)); }
    Point nearest_pond(double x, double y) const;
    Point water_dir(double x, double y) const;
    Point smell_dir(double x, double y) const;
    std::optional<Point> plan_trip(const Bacterium &b) const;
    void social(Bacterium &b);
    void unstick(Bacterium &b) const;
    bool event_is(Event e) const { return event == e; }
    void scale_ponds(double factor);               // allarga o restringe tutte le pozze

    // --- strumenti (mouse e tastiera)
    void paint_walls(double x, double y, double radius, bool on = true);
    void toggle_regions();
    std::array<int, 4> region_counts() const;
    void add_oasis(double x, double y);
    void add_pond(double x, double y);
    void erase(double x, double y, double radius);
    void add_toxin(double x, double y);
    Event start_event(Event e = Event::None);      // None = uno a caso
    void spawn(double x, double y);
    BacteriumPtr bacterium_at(double x, double y, double tolerance = 12.0) const;
    void reward(Bacterium &b);
    void punish(Bacterium &b);
    Stats stats() const;

    int gw = 0, gh = 0, sw = 0, sh = 0, smell_w = 0, smell_h = 0;
    int tick = 0;
    // terreno
    Field food;
    Grid<signed char> food_kind;
    Mask walls, river;
    Grid<Point> flow;                              // direzione della corrente
    std::vector<int> river_cells;
    std::vector<std::vector<Point>> river_lines;
    bool has_rivers = false, has_walls = false, regions = false;
    int walls_version = 0;
    bool food_dirty = true;                        // il cibo è cambiato fuori dalla ricrescita
    Terrain terrain{*this};                        // TERRENO VARIO: fango, gel, rocce, cunicoli
    ElasticFood elastic{*this};                    // CIBO ELASTICO: granuli spostati da chi passa
    Currents currents{*this};                      // ACQUA CHE SI MUOVE: correnti, vortici, scie
    std::vector<Oasis> oases;
    int oases_dried = 0;
    std::vector<Point> clusters, homes;
    std::vector<Pond> ponds, ponds_base;
    // vita
    std::vector<BacteriumPtr> bacteria;
    std::vector<std::shared_ptr<Corpse>> corpses;
    Environment env{*this};
    Biology bio{*this};
    Natura natura{*this};
    Colonies colonies{*this};
    Protozoa protozoa{*this};
    Symbiosis symbiosis{*this};                    // SIMBIOSI: nutrienti scambiati tra specie
    Multicell multicell{*this};                    // VITA MULTICELLULARE: corpi di cellule legate
    SpeciesTree tree;
    Missions missions{*this};                      // MISSIONI (F2)
    double move_scale = C::MOVE_SCALE;
    double regrow_mult = 1, water_mult = 1, regrow_season = 1;
    Event event = Event::None;
    double event_ticks = 0;
    int event_start = 0;
    std::vector<std::pair<int, Event>> event_log;
    bool arena = false;                            // mondo usato per l'arena
    std::map<int, int> built, farms;               // COSTRUZIONE: cella -> tick di scadenza
    // conti
    Counter deaths;
    struct Sounds {
        int divisions = 0, catches = 0, alarms = 0, deaths = 0;
    } sound_events;
    int births = 0, corpses_eaten = 0, cannibalized = 0, fights = 0, yields = 0, unmasked = 0, feigns = 0,
        traps = 0, walls_built = 0, farms_sown = 0, trades = 0, river_crossings = 0, teachings = 0,
        false_alarms = 0, imitations = 0, predators_born = 0;
    int omni_next = 0;                             // ONNIVORI: tick del prossimo arrivo (se non ce ne sono)
    double kin_shared = 0;                         // energia donata tra parenti
    double iq = -1, iq_food = 0;                   // INDICE DI INTELLIGENZA (100 = all'inizio)
    std::array<double, 4> iq_parts{}, iq_base{};   // cibo, fuga, caccia, previsione
    bool has_iq_base = false, has_iq_mark = false;
    struct IqMark {
        double food = 0, eaten = 0, alarms = 0;
        int tick = 0;
    } iq_mark;
    struct HistoryPoint {
        double population, food, predators;
    };
    std::deque<HistoryPoint> history;
    std::deque<HistoryRow> history_full;
    std::vector<Bacterium *> carnivores;

private:
    friend class Archive;
    friend void save_fields(class Archive &, World &);
    Field prey_scent, danger_scent, cannibal_scent, smell_dx, smell_dy;
    bool walls_dirty = false;
    // riassunto delle oasi (per pianificare i viaggi)
    struct OasisInfo {
        double x, y, food, carn, veg;
        int kind;
        bool pond;
    };
    std::vector<OasisInfo> oasis_info;
    // chi è appena morto resta in memoria per qualche tick: nemici, bersagli e
    // vicini dei tick prima possono ancora puntarlo
    std::deque<std::vector<std::shared_ptr<Body>>> graveyard;
    Buckets<Bacterium *> near_grid;
    Buckets<Corpse *> corpse_grid;
    struct Pass {
        double x[N_IN];
        double noise[N_OUT];
        Thought thought;
    };
    std::vector<Pass> passes;
    static void absorb(Bacterium &b, const Pass &p);

    double scent(const Field &f, double x, double y) const {
        return f(clampi(floordiv(x, C::SCENT_CELL), 0, sw - 1), clampi(floordiv(y, C::SCENT_CELL), 0, sh - 1));
    }
    int nearest_pond_index(double x, double y, double *d2 = nullptr) const;
    void new_oasis(double x, double y, double r, double fill, int kind = -1);
    void new_oasis_in(Point cluster, double r, double fill, const Point *near = nullptr);
    void update_fill(Oasis &o) const;
    void grow(Oasis &o, double units);
    void regrow();
    void update_food_smell();
    void update_scents();
    void make_rivers();
    void think_and_act();
    void neighbors_and_push();
    void meet(Bacterium &a, Bacterium &b, double dx, double dy, double d2, double min_d);
    void contest(Bacterium &a, Bacterium &b);
    void learn_trap(Bacterium &a);
    double free_direction(const Bacterium &a) const;
    double biofilm_shield(const Bacterium &b) const;
    void eyes();
    void carnivores_and_corpses();
    void carnivore_radio();
    void omnivores_arrive();
    void vegetarian_alarm();
    void check_trust(Bacterium &v);
    void meal(Bacterium &hunter, double gain);
    void births_and_deaths();
    void on_death(Bacterium &b);
    void age_corpses();
    void found_shapes();
    void decompose(const Corpse &c);
    void events();
    void end_event();
    void social_more(Bacterium &b);
    void build_or_farm(Bacterium &b);
    bool build_wall(double x, double y);
    void constructions();
    void measure_iq();
    void record_history();
};
