// IL SINGOLO BATTERIO: sensi, metabolismo, crescita, divisione, morte.
#pragma once
#include <deque>
#include <optional>
#include <string>

#include "genome.h"
#include "util.h"

class World;
struct Bacterium;
using BacteriumPtr = std::shared_ptr<Bacterium>;

struct Point {
    double x = 0, y = 0;
};

// Qualcosa che sta sul campo e può essere un bersaglio: un batterio o un cadavere
struct Body {
    double x = 0, y = 0, vx = 0, vy = 0;
    double radius = 0, heading = 0;
    double energy = 0;
    const bool corpse;
    explicit Body(bool is_corpse) : corpse(is_corpse) {}
    virtual ~Body() = default;
    virtual bool available() const = 0;     // batterio vivo, o cadavere ancora da mangiare
    virtual bool is_predator() const = 0;
};

// Cadavere: resta sul campo CORPSE_TICKS tick. I carnivori possono mangiarlo;
// quando scade, quel che resta torna nel terreno come nutriente.
struct Corpse : Body {
    double energy0 = 0;
    double ticks = 0;
    std::array<double, N_GENES> genes{};    // il DNA del morto (TRASFORMAZIONE)
    Corpse() : Body(true) {}
    explicit Corpse(const Bacterium &b);
    bool available() const override { return energy > 0.5 && ticks > 0; }
    bool is_predator() const override { return false; }
};

enum class Role { None, Forager, Breeder, Defender };   // SPECIALIZZAZIONE nel biofilm
const char *role_name(Role r);

enum EyeKind { EYE_NONE = -1, EYE_FOOD, EYE_WATER, EYE_MATE, EYE_WALL, EYE_ENEMY, N_EYE_KINDS };
// valore del tipo visto (moltiplicato per la vicinanza 0..1)
double eye_code(int kind);

struct ReceivedGenome {                    // INCROCI: il genoma avuto da un altro batterio
    GenomePtr genome;
    int colony = 0, species = 0;
};

struct Bacterium : Body {
    int id = 0;
    GenomePtr genome;
    int age = 0, generation = 0;
    double cooldown = 0;
    bool alive = true;
    std::string cause;                     // causa di morte
    int neighbors = 0;
    double last_turn = 0, last_thrust = 0, last_sprint = 0;
    bool resting = false;                  // fermo: metabolismo ridotto e recupero
    int digest = 0;                        // tick di digestione rimasti (carnivori)
    int kills = 0;
    bool bumped = false;                   // ha urtato qualcuno in questo tick
    // allarme
    Bacterium *threat = nullptr;           // carnivoro visto (vegetariani)
    double threat_d2 = 0;
    double alarm = 0, alarm_x = 0, alarm_y = 0;    // forza (0..1) e posto del pericolo
    Bacterium *alarm_from = nullptr;       // chi ha passato l'allarme
    int alarm_hops = 0;
    int alarm_origin = 0;                  // id di chi l'ha lanciato per primo (0 = nessuno)
    struct AlarmCheck {
        bool on = false;
        int origin = 0, deadline = 0;
        bool confirmed = false;
    } alarm_check;                         // FIDUCIA: allarme da verificare
    std::vector<std::pair<int, double>> trust;     // FIDUCIA: chi ha dato allarmi -> fiducia
    // acqua
    double water = 1.0;
    bool drinking = false;
    // letargo, spora, ambiente
    int dormant = 0;                       // tick di letargo trascorsi (0 = sveglio)
    bool spore = false;
    double spore_age = 0;
    double env_stress = 0;
    bool quorum = false;
    double settle = 0;
    bool biofilm = false;
    double infected = 0;                   // tick prima di esplodere per un fago (0 = sano)
    int hgt = 0;                           // geni ricevuti per contatto
    int species = 0;
    // intelligenza
    double mem[2] = {0, 0};                // MEMORIA: due neuroni nascosti del tick prima
    double food_prev = 0, food_trend = 0;
    struct FoodMemory {
        double x, y;
        int tick;
        double amount;
    };
    std::optional<FoodMemory> food_mem;    // MAPPA MENTALE: il posto migliore dove ha mangiato
    std::optional<Point> water_mem;        // MAPPA MENTALE: l'ultima pozza usata
    bool has_trace = false;
    Trace trace{};                         // APPRENDIMENTO: traccia delle prove fatte
    double learn_energy = 0, learn_base = 0;
    int explore = 0;                       // CURIOSITÀ: tick di esplorazione rimasti
    double explore_dir = 0;
    int liar = 0;                          // INGANNO: tick di falso allarme in corso
    std::optional<Point> aim;              // RUOLI: punto puntato da un aggiratore
    std::deque<std::pair<int, std::string>> diary;
    std::vector<BacteriumPtr> daughters;   // le figlie, dopo la divisione
    bool has_last = false;
    double last_x[N_IN] = {}, last_h[N_HID] = {};    // ultimi sensi e neuroni (per vederli)
    // caccia
    Body *target = nullptr;                // preda più vicina vista
    double target_d2 = 0;
    Bacterium *alt = nullptr;              // carnivoro più vicino (per i cannibali)
    double alt_d2 = 0;
    Body *shared = nullptr;                // preda segnalata da un compagno
    Bacterium *informer = nullptr;         // il compagno che l'ha segnalata
    int hops = 0;
    bool grazing = false;                  // ONNIVORI: senza prede, ora cerca cibo vegetale
    double meat = 0;                       // energia presa da prede e cadaveri da quando è nato
    int pack = 0;                          // alleati carnivori vicini (branco)
    std::vector<Bacterium *> crowd;        // vicini
    // AI avanzata
    double eyes[C::EYE_RAYS] = {};
    int eye_kind[C::EYE_RAYS];
    double voice = 0, heard = 0, heard_side = 0;
    bool has_pred = false;                 // PREVISIONE: sensi previsti per il tick dopo
    double pred[N_PRED] = {}, h_prev[N_HID] = {};
    double surprise = 0.1;
    double hunger = 0, fear = 0, satiety = 0;        // ORMONI
    struct Episode {
        double reward;
        Trace trace;
    };
    std::vector<Episode> episodes;         // SONNO: ricordi importanti
    int yield_t = 0;                       // FALCHI E COLOMBE: tick in cui cede il posto
    int contest_t = -999;
    int feign = 0;                         // FINTA MORTE: tick rimasti
    struct Trap {
        double x, y;
        int tick;
    };
    std::optional<Trap> trap;              // TRAPPOLA: la pozza dove ha cacciato
    bool lurking = false;                  // appostato in attesa
    std::optional<Point> plan;             // PIANO DI VIAGGIO: l'oasi scelta
    int plan_tick = -9999;
    int team = -1;                         // ARENA: squadra (campione)
    int favored = 0;                       // ALLEVAMENTO: premi (+) e punizioni (-)
    double cells[C::MEM_CELLS] = {};
    int focus = -1;
    Role role = Role::None;
    std::vector<int> allies;               // SCAMBIO: alleati (id)
    bool playing = false;                  // GIOCO
    std::array<double, 3> taste{1, 1, 1};  // CIBI: quanto ha imparato che rende ogni tipo
    std::array<double, 3> pref{1, 1, 1};   // preferenza (taste normalizzato)
    int colony = 0;
    using Mate = ReceivedGenome;
    std::optional<Mate> mate;              // INCROCI: genoma ricevuto da un'altra colonia
    bool hybrid = false, hybrid_far = false;
    struct RiverEntry {
        double x, y, fx, fy;
    };
    std::optional<RiverEntry> river_in;    // FIUMI: dove è entrato in acqua
    double drowning = 0;
    int crossed = 0;
    double river_skill = 0;                // nuoto imparato attraversando
    int venture = 0;                       // traversata del fiume in corso
    int hunt_t = 0;                        // tick di inseguimento di un protozoo
    double hunt_x = 0, hunt_y = 0;
    // BIOLOGIA REALE (biology.cpp): fattori ricalcolati ogni ENV_UPDATE_EVERY tick
    double bio_metab = 1, bio_grow = 1, bio_speed = 1, bio_yield = 1;
    double bio_q = 1;                      // Q10
    double bio_divsize = 1;                // legge di crescita
    bool has_bias = false;                 // tassie: direzione verso cui virare piano
    double bias_x = 0, bias_y = 0;
    double persister = 0;                  // cellula persistente (tick che restano)
    int pole_age = 0;
    double filament = 0;                   // filamentazione SOS
    double reserve = 0;                    // riserve di glicogeno
    int last_kind = -1;                    // ultimo tipo di cibo mangiato (diauxia)
    int diauxie = 0;
    double fatigue = 0;
    bool crispr = false;
    bool heat_shock = false, uv = false, swarmer = false;
    double exo[2] = {0, 0};                // esoenzimi dei vicini (proteasi, lipasi)
    double enzyme_temp = 1;
    double fermented = 0;                  // cibo fermentato dall'ultimo aggiornamento
    double stressed = 0;                   // danno recente (mutazioni da stress)
    // NATURA (natura.cpp)
    double iron_f = 1, dry_k = 1;
    bool has_acclim = false;
    double acclim = 0;                     // temperatura a cui si è abituato
    double temp_shift = 0;
    double cold_shock = 0;
    double starve_t = 0;
    bool rpos = false;                     // fase stazionaria
    bool prophage = false;
    int bdello = 0;                        // tick prima che il Bdellovibrio lo faccia esplodere
    bool fruit = false;                    // spora di un corpo fruttifero
    double res_k = 1;                      // resistenza regolata
    double germ_k = 1;                     // soglia personale di germinazione
    // raccolti dal mondo a ogni tick (vicini, vista, voci)
    struct Seen {
        double dx, dy, d2;
        int kind;
    };
    std::vector<Seen> seen;
    double vis2 = 0, eye_r2 = 0, hear_r2 = 0;
    double heard_sum = 0, heard_side_sum = 0;
    int heard_n = 0;

    Bacterium(double x, double y, GenomePtr genome = nullptr, double energy = C::START_ENERGY,
              double radius = C::MIN_RADIUS, int generation = 0, std::optional<double> heading = {});
    struct Empty {};
    explicit Bacterium(Empty) : Body(false) {}       // vuoto: lo riempie il caricamento
    static int next_id;

    // CORPI MORBIDI: membrana divisa in SOFT_N punti (0 = davanti); quanto ognuno è
    // rientrato (-) o sporge (+), in frazione del raggio, e quanto in fretta si muove
    static constexpr int SOFT_N = 16;
    float soft[SOFT_N] = {}, soft_v[SOFT_N] = {};
    bool wobbling = false;                 // la membrana si sta muovendo
    double pinch = 0;                      // tick di strozzatura: sta per dividersi
    double supply[2] = {1, 1};             // SIMBIOSI: scorta di vitamine e amminoacidi che arrivano da fuori
    double nourished = 1;                  // il più scarso dei nutrienti che non fabbrica
    int body = 0, body_size = 1;           // CORPO: numero dell'organismo di cui fa parte (0 = da sola) e sue cellule
    bool soma = false;                     // lavora per le altre e non si divide
    unsigned char ground = 0;              // TERRENO sotto di lui (un Ground), ricalcolato a ogni tick

    double gene(Gene g) const { return genome->genes[g]; }
    double trait(Trait t) const { return genome->traits[t]; }
    // FORMA: quanto è sfera, bastoncino lungo o spirale (0..1)
    double sphere() const { return C::SHAPES ? std::max(0.0, 1.0 - 2.0 * trait(T_elong)) : 0.0; }
    double long_rod() const { return C::SHAPES ? std::max(0.0, 2.0 * trait(T_elong) - 1.0) : 0.0; }
    double spiral() const { return C::SHAPES ? clamp(2.5 * (trait(T_curl) - 0.4), 0.0, 1.0) : 0.0; }
    int flagella() const { return C::SHAPES ? static_cast<int>(std::lround(trait(T_flagella))) : 1; }
    double bulk() const { return radius * (1.0 + C::MULTI_BULK * (body_size - 1)); }    // ingombro visto da un carnivoro
    double glue() const { return C::MULTICELL && !predator() ? C::MULTI_COST * trait(T_adhesion) : 0.0; }
    // SIMBIOSI: quanto pesa sul metabolismo fabbricare i nutrienti (1 = come la media dei fondatori)
    double synthesis() const {
        if (C::SYMBIOSIS == 0 || predator()) return 1.0;
        return 1.0 + C::SYMB_COST * (trait(T_vitamins) + trait(T_aminos) - TRAITS[T_vitamins].mean - TRAITS[T_aminos].mean);
    }
    double exposed() const { return 1.0 + C::ROD_LOSS * long_rod() - C::SPHERE_SAVE * sphere(); }    // superficie
    enum Shape { Rod, LongRod, Sphere, Spiral, N_SHAPES };
    Shape shape() const;
    const char *shape_name() const;
    double pinched() const { return C::DIVIDE_TICKS > 0 ? std::min(1.0, pinch / C::DIVIDE_TICKS) : 0.0; }
    void dent(double angle, double depth);           // ammaccatura (angolo nel campo)
    void soften();                                   // la membrana torna in forma
    bool available() const override { return alive; }
    bool is_predator() const override { return genome->predator; }
    bool predator() const { return genome->predator; }
    bool cannibal() const { return genome->cannibal; }
    bool omnivore() const { return genome->omnivore; }
    bool hunting() const { return predator() && !grazing; }     // cerca prede (e non cibo vegetale)
    double max_energy() const { return 20.0 + 3.0 * radius * radius; }
    double lifespan() const;
    bool is_sentinel() const { return !predator() && gene(G_sentinel) > 0.5; }
    bool is_flanker() const { return predator() && gene(G_flank) > 0.5; }
    bool is_hawk() const { return !predator() && gene(G_aggression) > 0.5; }
    bool is_trapper() const { return predator() && gene(G_ambush) > 0.5; }
    bool scavenger() const { return predator() && gene(G_diet) >= C::DIET_SPLIT; }
    bool is_kin(const Bacterium &o) const;           // PARENTELA
    bool fooled_by(const Bacterium &prey) const;     // FINTA MORTE
    double hunt_skill() const;                       // resa sulle prede vive
    double scavenge_skill() const;                   // resa sui cadaveri
    double swim_power() const;                       // nuoto: gene + esperienza
    double metabolism() const;
    double digestion(int kind) const;
    const char *kind_name() const;                   // "vegetariano", "predatore", ...

    void sense(World &w, double (&x)[N_IN]);
    void step(World &w, const double (&decision)[N_OUT]);
    void log(int tick, std::string text);
    void die(const char *why) {
        alive = false;
        cause = why;
    }
    void wake_up();                                  // fine del letargo o germinazione
    void remember(double adv, const Trace &t);
    bool can_eat(const Bacterium &prey) const;
    void scavenge(Corpse &c);
    double devour(Bacterium &prey);
    void feed(double amount);
    bool can_divide() const;
    std::array<BacteriumPtr, 2> divide(bool starving, bool hard_times);

private:
    struct Steer {
        double ahead, left, right;
    };
    Steer steer(double dx, double dy, double strength, double side_gain = 1.0) const;
    Point lead(const Body &t, double own_speed) const;     // MODELLO DEGLI ALTRI
    double sense_cost() const;
    void learn_taste(int kind, double value);
    std::optional<FoodMemory> food_in_sight(World &w) const;
    void dream();
    bool skf(World &w);
    void river(World &w);
    void bounce_walls();
    void stop();
    void step_dormant(World &w);
    void starve(World &w);
    bool venture_found(World &w, int k);
};
