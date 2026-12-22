#include "bacterium.h"

#include "world.h"

int Bacterium::next_id = 0;

const char *role_name(Role r) {
    switch (r) {
        case Role::Forager: return "raccoglitore";
        case Role::Breeder: return "riproduttore";
        case Role::Defender: return "difensore";
        default: return "";
    }
}

double eye_code(int kind) {
    switch (kind) {
        case EYE_FOOD: return 1.0;       // per un carnivoro il "cibo" è una preda
        case EYE_WATER: return 0.6;
        case EYE_MATE: return 0.3;
        case EYE_WALL: return -0.5;      // anche il bordo del campo
        case EYE_ENEMY: return -1.0;     // un carnivoro (o un cannibale, per un carnivoro)
        default: return 0.0;
    }
}

Corpse::Corpse(const Bacterium &b) : Body(true) {
    x = b.x;
    y = b.y;
    radius = b.radius;
    heading = b.heading;
    energy0 = C::CORPSE_ENERGY * b.radius * b.radius + std::max(b.energy, 0.0);
    energy = energy0;
    ticks = C::CORPSE_TICKS;
    genes = b.genome->genes;
}

Bacterium::Bacterium(double x_, double y_, GenomePtr g, double energy_, double radius_, int generation_,
                     std::optional<double> heading_)
    : Body(false) {
    id = ++next_id;
    x = x_;
    y = y_;
    heading = heading_ ? *heading_ : uniform(0, TAU);
    genome = g ? std::move(g) : std::make_shared<Genome>(Genome::founder());
    energy = learn_energy = energy_;
    radius = radius_;
    generation = generation_;
    cooldown = std::floor(C::DIVISION_COOLDOWN / 2);
    std::fill(std::begin(eye_kind), std::end(eye_kind), static_cast<int>(EYE_NONE));
}

// --- proprietà derivate ----------------------------------------------------

double Bacterium::lifespan() const {
    double k = predator() ? C::CARNIVORE_LIFESPAN_FACTOR : 1.0;
    // POLO VECCHIO: chi eredita il polo vecchio da molte generazioni vive meno
    return gene(G_max_age) * k * (1.0 - std::min(C::POLE_AGING_MAX, C::POLE_AGING * pole_age));
}

const char *Bacterium::kind_name() const {
    if (!predator()) return "vegetariano";
    if (omnivore()) return "onnivoro";
    return cannibal() ? "cannibale" : scavenger() ? "saprofago" : "predatore";
}

Bacterium::Shape Bacterium::shape() const {
    return spiral() > 0.25 ? Spiral : sphere() > 0.4 ? Sphere : long_rod() > 0.4 ? LongRod : Rod;
}
const char *Bacterium::shape_name() const {
    static const char *names[N_SHAPES] = {"bastoncino", "bastoncino lungo", "sfera", "spirale"};
    return names[shape()];
}

double Bacterium::metabolism() const {
    double k = predator() ? C::CARNIVORE_METABOLISM : 1.0;
    double rest = resting ? C::REST_METABOLISM : 1.0;
    double cost = rest * C::BASE_METABOLISM * radius * radius * (synthesis() + glue()) + C::MOVE_COST * (vx * vx + vy * vy) * radius +
                  C::SENSE_COST * gene(G_sense_radius) +
                  C::SPEED_TRAIT_COST * gene(G_max_speed) * (biofilm ? C::FLAGELLA_BIOFILM : 1.0) +
                  C::EFFICIENCY_TRAIT_COST * gene(G_efficiency)
                  // geni "chimici" (tossine, resistenze), biofilm e ambiente
                  + C::TOXIN_COST * gene(G_toxin) + C::RESISTANCE_COST * gene(G_resistance) * res_k +
                  C::PHAGE_RES_COST * gene(G_phage_res) + (biofilm ? C::BIOFILM_COST : 0.0) +
                  C::CAMO_COST * gene(G_camo) + C::BRAIN_CONN_COST * genome->brain.size   // un cervello grande costa
                  + C::VOICE_COST * std::fabs(voice)                                      // parlare costa
                  + sense_cost() + C::FLAGELLUM_COST * (flagella() - 1) + (role == Role::Defender ? C::DEFENDER_COST : 0.0) + env_stress;
    return k * cost * (playing ? C::PLAY_COST : 1.0) * bio_metab *
           (energy < C::MAINTENANCE_LOW * max_energy() ? C::MAINTENANCE_METAB : 1.0);
}

// EVOLUZIONE DEI SENSI: ogni senso costa in proporzione al gene, e sotto
// SENSE_MIN il senso non c'è e non costa niente. Più gli altri geni che costano.
double Bacterium::sense_cost() const {
    double cost = 0;
    auto sense = [&](Gene g, double k) {
        if (gene(g) >= C::SENSE_MIN) cost += k * gene(g);
    };
    sense(G_eyesight, C::EYESIGHT_COST);
    sense(G_hearing, C::HEARING_COST);
    sense(G_smell, C::SMELL_COST);
    double enz = C::ENZYME_COST * (gene(G_protease) + gene(G_lipase));
    if (last_kind == 0 && !diauxie) enz *= 1.0 - C::CATABOLITE_SAVE;    // REPRESSIONE DA CATABOLITA
    cost += enz;
    cost += C::PHOTO_COST * gene(G_photo) + C::SIDEROPHORE_COST * gene(G_siderophore) +
            C::PIGMENT_COST * gene(G_pigment) + C::MAGNETO_COST * gene(G_magneto);
    cost += C::SWIM_COST * gene(G_swim);        // FIUMI: flagelli da nuotatore
    cost += C::HUNTER_COST * gene(G_hunter);    // armi contro i protozoi
    // NATURA: parete spessa, capsula, siringa, nitrogenasi, osmoprotettori
    cost += C::GRAM_COST * gene(G_gram) + C::CAPSULE_COST * gene(G_capsule) + C::T6SS_COST * gene(G_t6ss) +
            C::NFIX_COST * gene(G_nfix) + C::OSMO_COST * gene(G_osmo) + C::SULFUR_COST * gene(G_sulfur) +
            C::QUENCH_COST * gene(G_quench);
    if (!predator()) cost += C::BACTERIOCIN_COST * gene(G_bacteriocin);
    return cost;
}

// Stessa specie, stessa colonia e colore (marcatore genetico) molto simile
bool Bacterium::is_kin(const Bacterium &o) const {
    if (o.species != species || o.predator() != predator() || o.colony != colony) return false;
    double dh = std::fabs(gene(G_hue) - o.gene(G_hue));
    return std::min(dh, 1.0 - dh) < C::KIN_HUE;
}

// Un predatore (non un saprofago) crede che la preda immobile sia morta (ogni
// predatore ci casca o no, sempre uguale)
bool Bacterium::fooled_by(const Bacterium &prey) const {
    return prey.feign && !scavenger() &&
           static_cast<double>((id * 7919LL + prey.id * 104729LL) % 1000) < C::FEIGN_FOOL * 1000;
}

double Bacterium::hunt_skill() const {
    return C::DIET_MIN_SKILL + (1 - C::DIET_MIN_SKILL) * std::pow(1 - gene(G_diet), C::DIET_EXPONENT);
}
double Bacterium::scavenge_skill() const {
    return C::DIET_MIN_SKILL + (1 - C::DIET_MIN_SKILL) * std::pow(gene(G_diet), C::DIET_EXPONENT);
}
double Bacterium::swim_power() const { return std::min(1.0, gene(G_swim) + C::RIVER_LEARN * river_skill); }

// Quanto digerisce di un tipo di cibo (0..1): gli zuccheri tutti, proteine e
// grassi secondo l'enzima
double Bacterium::digestion(int kind) const {
    double d = 1.0;
    if (kind != 0) {
        double g = gene(kind == 1 ? G_protease : G_lipase);
        // ESOENZIMI: anche gli enzimi rilasciati dai vicini aiutano
        g = std::max(g, (1 - C::EXOENZYME_SHARE) * g + C::EXOENZYME_SHARE * exo[kind - 1]);
        d = C::DIGEST_MIN + (1.0 - C::DIGEST_MIN) * g;
    }
    d *= enzyme_temp;
    if (diauxie) d *= C::DIAUXIE_FACTOR;      // DIAUXIA: sta cambiando enzimi
    return d;
}

// RICERCA DEL CIBO MIGLIORE: aggiorna quanto rende quel tipo di cibo
void Bacterium::learn_taste(int kind, double value) {
    taste[kind] += C::TASTE_LEARN * (value - taste[kind]);
    double top = std::max({taste[0], taste[1], taste[2]});
    for (int k = 0; k < 3; k++) pref[k] = std::max(C::TASTE_MIN, taste[k] / top);
}

void Bacterium::log(int tick, std::string text) {
    diary.emplace_back(tick, std::move(text));
    while (diary.size() > static_cast<size_t>(C::DIARY_LEN)) diary.pop_front();
}

// --- sensi -------------------------------------------------------------------

// Sensi "cibo davanti/sinistra/destra" che puntano verso (dx, dy)
Bacterium::Steer Bacterium::steer(double dx, double dy, double strength, double side_gain) const {
    double rel = wrap_angle(std::atan2(dy, dx) - heading);
    return {strength * std::max(0.0, std::cos(rel)), strength * std::max(0.0, -std::sin(rel)) * side_gain,
            strength * std::max(0.0, std::sin(rel)) * side_gain};
}

// MODELLO DEGLI ALTRI: dove sarà `t` quando lo raggiungo? Mira davanti a lui,
// tanto più quanto è alto il gene foresight
Point Bacterium::lead(const Body &t, double own_speed) const {
    double ticks = std::hypot(t.x - x, t.y - y) / std::max(own_speed, 0.1);
    double k = std::min(C::FORESIGHT_TICKS, gene(G_foresight) * C::FORESIGHT_MAX * ticks);
    return {t.x + t.vx * k, t.y + t.vy * k};
}

void Bacterium::sense(World &w, double (&out)[N_IN]) {
    const double r = gene(G_sense_radius);
    if (omnivore()) {
        // ONNIVORI: la preda viene prima di tutto; senza prede e con fame si
        // ripiega sul cibo vegetale, finché le forze tornano
        const bool prey = (target && target->available()) || (shared && shared->available());
        const bool before = grazing;
        grazing = !prey && energy < (before ? C::OMNI_GRAZE_STOP : C::OMNI_GRAZE_BELOW) * max_energy();
        if (grazing && !before) {
            plan.reset();                          // il viaggio di caccia non serve più
            lurking = false;
            aim.reset();
            log(w.tick, "non trova prede: mangia vegetale");
        } else if (before && !grazing) {
            plan.reset();
            food_mem.reset();
            if (prey) log(w.tick, "vede una preda e torna a cacciare");
        }
    }
    const bool pred_ = hunting();
    // per un predatore il "cibo" sono le prede; i vegetariani "sentono" il
    // cibo pesato da quanto lo gradiscono
    auto smell = [&](double px, double py) { return pred_ ? w.prey_at(px, py) : w.taste_at(*this, px, py); };
    auto probe_at = [&](double angle, double dist) -> Point {
        double a = heading + angle;
        return {x + std::cos(a) * dist, y + std::sin(a) * dist};
    };
    double here = smell(x, y);
    // MEMORIA: il cibo è aumentato o diminuito rispetto al tick prima?
    const double trend = clamp((here - food_prev) * C::FOOD_TREND_SCALE, -1.0, 1.0);
    food_prev = here;
    food_trend = trend;
    // MAPPA MENTALE: ricorda il posto più ricco dove è stato
    if (!pred_ && here > C::MEMORY_FOOD_MIN &&
        (!food_mem || here >= food_mem->amount * 0.8 || w.tick - food_mem->tick > C::MEMORY_FADE / 2))
        food_mem = FoodMemory{x, y, w.tick, here};

    // pericolo: per i vegetariani tutti i carnivori, per i carnivori normali i
    // cannibali; un cannibale non teme nessuno
    auto danger_fn = [&](const Point &p) {
        return !predator() ? w.danger_at(p.x, p.y) : !cannibal() ? w.cannibal_at(p.x, p.y) : 0.0;
    };
    double danger = danger_fn({x, y});
    double danger_side = danger_fn(probe_at(PI / 4, r)) - danger_fn(probe_at(-PI / 4, r));
    if (!predator() && alarm > 0.05 && !liar) {
        // ALLARME: sa dove sta il carnivoro (visto o segnalato dai compagni)
        double rel = wrap_angle(std::atan2(alarm_y - y, alarm_x - x) - heading);
        double side = std::sin(rel);
        if (std::cos(rel) > 0 && std::fabs(side) < 0.5) side = side >= 0 ? 0.5 : -0.5;   // davanti: gira deciso
        danger = std::max(danger, alarm);
        danger_side = side * alarm;
    }

    auto food_probe = [&](double angle) {
        Point p = probe_at(angle, r);
        return smell(p.x, p.y) - here;
    };
    Steer s{food_probe(0.0), food_probe(-PI / 4), food_probe(PI / 4)};
    if (here > C::MEMORY_FOOD_MIN && !pred_) plan.reset();              // arrivato: il viaggio è finito
    if (food_mem && w.tick - food_mem->tick > C::MEMORY_FADE) food_mem.reset();    // ricordo svanito
    if (here < 0.03 && std::fabs(s.ahead) + std::fabs(s.left) + std::fabs(s.right) < 0.03) {
        if (food_mem && !pred_) {
            // MAPPA MENTALE: torna dove ricordava del cibo; se arrivato non c'è
            // più niente, cancella il ricordo
            double dx = food_mem->x - x, dy = food_mem->y - y;
            if (dx * dx + dy * dy < C::MEMORY_REACH * C::MEMORY_REACH) food_mem.reset();
            else s = steer(dx, dy, 0.4);
        }
        if (!food_mem || pred_) {
            // PIANIFICARE IL VIAGGIO: nel deserto sceglie l'oasi migliore e la
            // rivede ogni PLAN_EVERY tick
            if (!plan || w.tick - plan_tick > C::PLAN_EVERY) {
                std::optional<Point> old = plan;
                plan = w.plan_trip(*this);
                plan_tick = w.tick;
                if (plan && !(old && old->x == plan->x && old->y == plan->y))
                    log(w.tick, "pianifica il viaggio verso un'oasi");
            }
            if (plan) s = steer(plan->x - x, plan->y - y, 0.35);
            else {
                // senza piano segue il "profumo" lontano delle oasi
                Point d = w.smell_dir(x, y);
                s = steer(d.x, d.y, 0.3);
            }
        }
    }
    const double smell_k = gene(G_smell) >= C::SENSE_MIN ? 2.0 * gene(G_smell) : 0.0;     // OLFATTO evoluto
    if (!pred_ && smell_k != 0) {
        // CHEMIOTASSI: i nutrienti si diffondono dalle oasi e creano un
        // gradiente; il batterio confronta la concentrazione davanti e ai lati
        // con quella dove si trova e risale verso il più concentrato
        double c0 = w.env.chemo_at(x, y);
        auto grad = [&](double angle) {
            Point p = probe_at(angle, C::CHEMO_PROBE);
            return clamp((w.env.chemo_at(p.x, p.y) - c0) / C::CHEMO_SCALE, 0.0, 1.0);
        };
        s.ahead += C::CHEMO_WEIGHT * smell_k * grad(0.0);
        s.left += C::CHEMO_WEIGHT * smell_k * grad(-PI / 4);
        s.right += C::CHEMO_WEIGHT * smell_k * grad(PI / 4);
    }
    if (pred_) {
        // Un carnivoro punta la preda che vede lui; se non ne vede, quella che
        // gli ha segnalato un compagno via radio (COMM_RADIUS).
        const Body *t = nullptr;
        double scale = 1.0;
        if (target && target->available()) {
            t = target;
            scale = C::CARN_VIEW;
        } else if (shared && shared->available()) {
            t = shared;
            scale = C::COMM_RADIUS * (hops + 1) + C::CARN_VIEW;
        }
        here = 0.0;
        aim.reset();
        if (t) {
            double dx = t->x - x, dy = t->y - y;
            if (is_flanker() && !t->corpse && dx * dx + dy * dy > C::FLANK_OFFSET * C::FLANK_OFFSET) {
                // RUOLI: l'aggiratore mira dove la preda sta andando, un po' di
                // lato, per tagliarle la strada; l'inseguitore la punta dritta
                double side = id % 2 ? 1 : -1, sp = std::hypot(t->vx, t->vy) + 1e-6;
                aim = Point{t->x + t->vx * C::FLANK_LEAD - t->vy / sp * C::FLANK_OFFSET * side,
                            t->y + t->vy * C::FLANK_LEAD + t->vx / sp * C::FLANK_OFFSET * side};
                dx = aim->x - x;
                dy = aim->y - y;
            } else if (!t->corpse && gene(G_foresight) > 0.05) {
                // MODELLO DEGLI ALTRI: l'inseguitore mira dove la preda sta andando
                Point p = lead(*t, gene(G_max_speed) * w.move_scale * C::CARNIVORE_SPEED_FACTOR);
                dx = p.x - x;
                dy = p.y - y;
            }
            double rel = wrap_angle(std::atan2(dy, dx) - heading);
            double near = std::max(0.0, 1.0 - std::hypot(dx, dy) / scale);
            s = {near * std::max(0.0, std::cos(rel)), near * std::max(0.0, -std::sin(rel)) * 2,
                 near * std::max(0.0, std::sin(rel)) * 2};
            // "cibo qui" = preda a portata di bocca: finché è lontana il vecchio
            // istinto "qui non c'è cibo, nuota" lo fa scattare
            if (t == target) here = near * near * near * near;
        }
        lurking = false;
        if (!t && trap && is_trapper() && w.tick - trap->tick < C::TRAP_FADE) {
            // TRAPPOLA: torna alla pozza dove ha già cacciato e aspetta fermo
            // che le prede vengano a bere
            double dx = trap->x - x, dy = trap->y - y;
            if (dx * dx + dy * dy < C::TRAP_WAIT * C::TRAP_WAIT) {
                lurking = true;
                here = 1.0;
                s = {0, 0, 0};
            } else s = steer(dx, dy, 0.4);
        }
    }

    bool exploring = false;
    if (explore && !(pred_ && target)) {
        // CURIOSITÀ: esplora in una direzione nuova finché trova cibo
        if (here > C::MEMORY_FOOD_MIN) explore = 0;
        else {
            exploring = true;
            s = steer(std::cos(explore_dir), std::sin(explore_dir), 0.4);
        }
    }
    if (is_sentinel() && !exploring && neighbors > C::SENTINEL_CROWD && !crowd.empty() && alarm < 0.3) {
        // VEDETTA: in mezzo al gruppo si sposta verso il bordo per fare la guardia
        double cx = 0, cy = 0;
        for (const Bacterium *b : crowd) {
            cx += b->x;
            cy += b->y;
        }
        s = steer(x - cx / crowd.size(), y - cy / crowd.size(), 0.4);
        here = std::min(here, 0.2);
    }

    // SETE: con poca acqua il batterio va alla pozza più vicina e beve. Un
    // vegetariano ci va appena la riserva scende sotto WATER_SEEK; un carnivoro
    // preferisce finire la caccia, a meno che la sete sia urgente.
    bool thirsty = water < C::WATER_SEEK || (drinking && water < C::WATER_FULL);
    if (pred_ && thirsty) {
        bool busy = (target && target->available()) || (shared && shared->available());
        thirsty = water < C::WATER_URGENT || !busy;
    }
    if (thirsty) {
        if (drinking) {
            here = 1.0;       // dentro la pozza: si ferma e beve
            s = {0, 0, 0};
        } else {
            // MAPPA MENTALE: torna alla pozza che ricorda; se non ne conosce,
            // segue l'umidità verso la più vicina
            Point d = water_mem ? Point{water_mem->x - x, water_mem->y - y} : w.water_dir(x, y);
            here = 0.0;
            s = steer(d.x, d.y, 0.5, 2.0);
        }
    }

    // ORMONI ED EMOZIONI: la paura sale col pericolo e si spegne piano; la fame
    // segue lentamente la mancanza di energia
    fear = std::max(fear * C::FEAR_DECAY, std::min(1.0, danger));
    hunger += C::HUNGER_RATE * ((1.0 - energy / max_energy()) - hunger);

    out[IN_FOOD] = here;
    out[IN_FOOD_AHEAD] = s.ahead;
    out[IN_FOOD_LEFT] = s.left;
    out[IN_FOOD_RIGHT] = s.right;
    out[IN_ENERGY] = std::min(energy / 100.0, 2.0);
    out[IN_CROWD] = std::min(neighbors / 6.0, 2.0);
    out[IN_SIZE] = radius / gene(G_division_size);
    out[IN_DANGER] = danger;
    out[IN_DANGER_SIDE] = danger_side;
    out[IN_BIAS] = 1.0;
    out[IN_TREND] = trend;
    out[IN_MEM_A] = mem[0];
    out[IN_MEM_B] = mem[1];
    for (int k = 0; k < C::EYE_RAYS; k++) out[IN_EYE0 + k] = eyes[k];
    out[IN_HEARD] = heard;
    out[IN_HEARD_SIDE] = heard_side;
    out[IN_SURPRISE] = std::min(1.0, surprise * C::SURPRISE_SCALE);
    out[IN_HUNGER] = hunger;
    out[IN_FEAR] = fear;
    out[IN_SATIETY] = satiety;
    for (int k = 0; k < C::MEM_CELLS; k++) out[IN_CELL0 + k] = cells[k];
}

// --- un passo di vita ---------------------------------------------------------

void Bacterium::stop() {
    vx = vy = 0.0;
    resting = true;
    voice = 0.0;
    last_turn = last_thrust = last_sprint = 0.0;
}

// LETARGO: immobile, non consuma; dopo DORMANCY_TICKS si ricarica
void Bacterium::step_dormant(World &w) {
    stop();
    dormant++;
    if (dormant % I(C::SLEEP_REPLAY_EVERY) == 0) dream();      // SONNO: ripassa i ricordi importanti
    if (dormant > C::DORMANCY_TICKS) {
        dormant = 0;
        energy = C::DORMANCY_WAKE_ENERGY * max_energy();
        log(w.tick, "si risveglia dal letargo");
    } else if (dormant >= C::DORMANCY_LOOK_MIN && (dormant + id) % I(C::DORMANCY_LOOK_EVERY) == 0) {
        // CIBO VICINO: se lo vede (sotto di sé o entro la sua vista) si riprende
        // con un po' di energia e ci va
        if (auto spot = food_in_sight(w)) {
            dormant = 0;
            energy = std::max(energy, C::DORMANCY_FOOD_ENERGY * max_energy());
            food_mem = spot;
            heading = std::atan2(spot->y - y, spot->x - x);
            log(w.tick, "vede del cibo vicino: esce dal letargo per mangiare");
        }
    }
    if (age > lifespan()) die("vecchiaia");
}

// decision = (rotazione, spinta, scatto, voce) calcolata dal cervello
void Bacterium::step(World &w, const double (&decision)[N_OUT]) {
    age++;
    if (cooldown > 0)      // il riproduttore del biofilm è pronto a dividersi prima
        cooldown = std::max(cooldown - (role == Role::Breeder ? C::BREEDER_COOLDOWN : 1) * bio_q, 0.0);
    if (filament) filament -= 1;
    if (digest > 0) digest--;

    if (bdello) {          // BDELLOPLASTO: un Bdellovibrio lo sta mangiando da dentro
        stop();
        return;
    }
    if (spore) {
        // SPORA: non invecchia, non consuma; è trasportata a caso dal mezzo
        age--;
        x += gauss(0, C::SPORE_DRIFT);
        y += gauss(0, C::SPORE_DRIFT);
        if (w.river_at(x, y)) {      // la corrente trascina le spore
            Point f = w.flow_at(x, y);
            x += f.x * C::RIVER_FLOW;
            y += f.y * C::RIVER_FLOW;
        }
        vx = vy = 0.0;
        bounce_walls();
        return;
    }
    if (dormant) {
        step_dormant(w);
        return;
    }
    if (persister) {
        // CELLULA PERSISTENTE: ferma, consuma pochissimo (bio_metab), aspetta
        stop();
        energy -= metabolism() * C::REST_METABOLISM;
        if (energy <= 0) {
            energy = 0.0;
            persister = 0;
        }
        if (age > lifespan()) die("vecchiaia");
        return;
    }
    if (feign) {
        // FINTA MORTE: immobile e muto come un cadavere
        feign--;
        stop();
        if (energy < C::REST_RECOVERY_CAP * max_energy()) energy += C::VEG_REST_GAIN * max_energy();
        water -= C::WATER_LOSS * w.water_mult;
        if (feign == 0) log(w.tick, "smette di fingersi morto");
        if (age > lifespan()) die("vecchiaia");
        return;
    }
    if (!predator() && threat && threat_d2 < C::FEIGN_DIST * C::FEIGN_DIST &&
        rnd() < C::FEIGN_CHANCE * gene(G_thanatosis)) {
        feign = I(C::FEIGN_TICKS);
        w.feigns++;
        log(w.tick, fmt("si finge morto davanti al carnivoro #%d", threat->id));
        return;
    }

    if (liar) liar--;
    if (yield_t) yield_t--;
    const bool bored = surprise < C::BORED;      // PREVISIONE: niente di nuovo -> noia
    if (explore) explore--;
    else if (w.has_rivers && (w.tick + id) % I(C::RIVER_LOOK_EVERY) == 0 && !predator() &&
             energy > C::RIVER_VENTURE_ENERGY * max_energy() && swim_power() >= C::SWIM_SAFE &&
             rnd() < C::RIVER_VENTURE) {
        // COLONIZZARE OLTRE IL FIUME: un buon nuotatore in forze che vede il
        // fiume vicino parte dritto per attraversarlo
        for (int k = 0; k < 8 && !venture_found(w, k); k++) {}
    } else if (food_prev < 0.2 && energy > 0.5 * max_energy() &&
               rnd() < C::EXPLORE_CHANCE * (gene(G_curiosity) + (bored ? 0.3 : 0.0))) {
        // CURIOSITÀ: parte a esplorare in una direzione a caso
        explore = I(C::EXPLORE_TICKS);
        explore_dir = uniform(0, TAU);
        log(w.tick, "parte a esplorare in una direzione nuova");
    }

    // 1) PENSARE: il cervello decide rotazione e spinta
    double turn = decision[OUT_TURN], thrust = decision[OUT_THRUST], sprint = decision[OUT_SPRINT];
    // LINGUAGGIO: sotto una certa soglia la voce è silenzio
    voice = std::fabs(decision[OUT_VOICE]) > C::VOICE_MIN ? decision[OUT_VOICE] : 0.0;
    // SAZIETÀ: dopo un buon pasto rallenta e digerisce
    thrust *= 1.0 - C::SATIETY_SLOW * satiety * (1.0 - fear);
    if (yield_t) thrust = std::max(thrust, 0.6);      // COLOMBA (o falco sconfitto): se ne va
    auto turn_to = [&](double want) { return clamp(wrap_angle(want - heading) / C::MAX_TURN, -1.0, 1.0); };
    if (hunt_t) {
        // CACCIATORE DI PROTOZOI: punta il protozoo a tutta forza
        hunt_t--;
        if (energy > C::EXHAUSTED * max_energy()) {
            turn = turn_to(std::atan2(hunt_y - y, hunt_x - x));
            thrust = std::max(thrust, C::HUNTER_THRUST);
        }
    } else if (venture) {
        // TRAVERSATA: il nuotatore tiene la rotta finché arriva all'altra riva
        venture--;
        if (threat || (energy < C::EXHAUSTED * 2 * max_energy() && !river_in))
            venture = 0;                 // (in acqua invece conviene finire la traversata)
        else {
            turn = turn_to(explore_dir);
            thrust = std::max(thrust, C::RIVER_VENTURE_THRUST);
        }
    }
    if (!predator() && energy < C::EXHAUSTED * max_energy() && !threat && !(venture && river_in))
        // SFINITO: un vegetariano senza forze si ferma a recuperare; fugge solo
        // se vede lui stesso il carnivoro (non per un allarme dei compagni)
        thrust = sprint = 0.0;
    last_turn = turn;
    last_thrust = thrust;
    last_sprint = sprint;

    // 2) MUOVERSI
    // moto browniano (più forte per i piccoli), CORSA E CAPRIOLA (se il cibo cala
    // la direzione cambia di più), MAGNETOTASSI (la bussola raddrizza)
    double noise = 0.05 * (1.0 + C::BROWNIAN_SMALL * std::max(0.0, (8.0 - radius) / 8.0));
    if (food_trend < -0.05 && !predator()) noise *= C::TUMBLE_NOISE;
    noise *= 1.0 - C::MAGNETO_STRAIGHT * gene(G_magneto);
    heading += turn * C::MAX_TURN * (1.0 - C::ROD_TURN * long_rod()) + gauss(0, noise);
    if (has_bias)       // TASSIE: piccola virata verso l'ossigeno o la temperatura giusta
        heading += clamp(wrap_angle(std::atan2(bias_y, bias_x) - heading), -C::TAXIS_TURN, C::TAXIS_TURN);
    // FATICA: lo scatto prolungato stanca
    sprint *= 1.0 - fatigue;
    fatigue = std::min(1.0, fatigue + C::FATIGUE_RATE * sprint);
    // lo scatto aumenta la velocità (e quindi il consumo, ∝ velocità²)
    double speed = thrust * gene(G_max_speed) * (1 + C::SPRINT_BONUS * sprint) * w.move_scale;
    if (predator()) speed *= C::CARNIVORE_SPEED_FACTOR;
    if (biofilm) speed *= C::BIOFILM_SPEED;      // attaccato al biofilm si muove poco
    speed *= 1.0 + C::FEAR_BOOST * fear;         // PAURA: adrenalina
    speed *= bio_speed;                          // freddo, sciame, matrice del biofilm
    speed *= (1.0 - C::SPHERE_SPEED * sphere()) * (1.0 + C::FLAGELLUM_SPEED * (flagella() - 1));    // FORMA
    speed *= w.terrain.speed(*this, ground);     // fango e gel
    if (pinch) speed *= C::DIVIDE_SPEED;         // si sta dividendo
    const double k = 1.0 - C::FRICTION;
    vx = vx * C::FRICTION + std::cos(heading) * speed * k;
    vy = vy * C::FRICTION + std::sin(heading) * speed * k;
    x += vx;
    y += vy;
    bounce_walls();
    if (w.wall_at(x, y) || (ground != G_CAVE && !w.terrain.fits(*this, x, y))) {
        // MURO (o cunicolo troppo stretto): torna indietro e rimbalza
        x -= vx;
        y -= vy;
        vx = vy = 0.0;
        heading += PI + uniform(-0.5, 0.5);
        if (w.wall_at(x, y)) w.unstick(*this);
    }
    // FIUMI: la corrente trascina, chi non sa nuotare si sfinisce
    if (w.has_rivers) river(w);

    // 3) MANGIARE (i carnivori vivono di prede, vedi World::neighbors_and_push)
    double factor = hunting() ? C::CARNIVORE_PLANT_FACTOR : 1.0;
    if (is_sentinel()) factor *= C::SENTINEL_EAT;     // la vedetta mangia meno: fa la guardia
    if (role == Role::Forager) factor *= C::FORAGER_EAT;      // chi raccoglie mangia di più
    else if (role == Role::Breeder) factor *= C::BREEDER_EAT;
    factor *= 1.0 + C::ROD_EAT * long_rod() - C::SPIRAL_EAT * spiral();      // FORMA: superficie che assorbe
    if (yield_t) factor = 0.0;                        // ha ceduto il posto: non mangia
    double food = 0.0, eaten = 0.0, gain = 0.0;
    if (factor != 0) {
        // CINETICA DI MONOD: si mangia in proporzione a cibo / (K + cibo)
        food = w.food_at(x, y);
        factor *= food > 0 ? (1.0 + C::MONOD_K) * food / (C::MONOD_K + food) : 0.0;
    }
    if (factor != 0) eaten = w.eat(x, y, C::EAT_RATE * radius * factor);
    if (eaten > 0) {
        w.env.add_waste(x, y, eaten);                 // mangiare produce rifiuti
        // TIPI DI CIBO: ogni tipo rende diversamente, secondo gli enzimi
        int kind = w.kind_at(x, y);
        if (kind != last_kind) {
            if (last_kind >= 0) diauxie = I(C::DIAUXIE_TICKS);      // DIAUXIA: cambio di enzimi
            last_kind = kind;
        }
        double value = C::FOOD_KIND_ENERGY[kind] * digestion(kind);
        if (omnivore()) {
            // ONNIVORI: l'energia del cibo vale come quella di una preda, ma
            // ne assorbono solo un decimo
            value = C::FOOD_KIND_ENERGY[kind];
            gain = eaten * C::FOOD_TO_ENERGY * value * C::PREDATION_EFFICIENCY * hunt_skill() * C::OMNI_PLANT_ENERGY;
        } else {
            // RESPIRAZIONE o FERMENTAZIONE (secondo il gene e l'ossigeno)
            gain = eaten * C::FOOD_TO_ENERGY * gene(G_efficiency) * value * bio_yield;
        }
        // i fermentatori (e chi trabocca di cibo) producono acetato
        fermented += eaten * ((1.0 - gene(G_aerobic)) + (food > C::OVERFLOW_FOOD ? 0.3 : 0.0));
        learn_taste(kind, value);
    }
    if (diauxie) diauxie--;
    energy += gain;
    if (!predator()) w.iq_food += gain;               // per l'indice di intelligenza
    // SAZIETÀ: sale mangiando, cala piano
    satiety = std::min(1.0, satiety * C::SATIETY_DECAY + C::SATIETY_GAIN * gain / max_energy());

    // 4) CONSUMARE energia (metabolismo)
    resting = vx * vx + vy * vy < C::REST_SPEED * C::REST_SPEED;
    if (resting && energy < C::REST_RECOVERY_CAP * max_energy()) {
        // RIPOSO: da fermo recupera energia (fino a una piccola riserva)
        if (predator()) energy += C::REST_RECOVERY - metabolism();
        else energy += C::VEG_REST_GAIN * max_energy();     // il vegetariano fermo non consuma
    } else energy -= metabolism();
    if (predator() && digest > 0 && resting && age % I(C::SLEEP_REPLAY_EVERY) == 0)
        dream();       // SONNO: il carnivoro che digerisce ripassa la caccia

    // 5) CRESCERE se c'è energia in eccesso
    if (energy > C::GROWTH_MIN_ENERGY && radius < gene(G_division_size) * bio_divsize &&
        energy > C::REST_RECOVERY_CAP * max_energy()) {
        double gr = C::GROWTH_RATE * bio_grow;        // latenza, Q10, ferro
        radius += gr;
        energy -= gr * C::GROWTH_ENERGY_COST;
    }
    // RISERVE DI GLICOGENO: il surplus si mette da parte, la fame lo usa
    const double top = max_energy();
    if (energy > C::RESERVE_IN * top && reserve < C::RESERVE_MAX * top) {
        double mv = std::min(C::RESERVE_RATE, energy - C::RESERVE_IN * top);
        energy -= mv;
        reserve += mv;
    } else if (energy < C::RESERVE_OUT * top && reserve > 0) {
        double mv = std::min(C::RESERVE_RATE, reserve);
        reserve -= mv;
        energy += mv;
    }
    // AUTOFAGIA: affamato e senza riserve, consuma il proprio corpo
    if (hunger > 0.8 && energy < 0.15 * top && reserve <= 0 && radius > C::MIN_RADIUS + 0.5 && !predator()) {
        radius -= C::SHRINK_RATE;
        energy += C::SHRINK_ENERGY;
    }
    energy = std::min(energy, max_energy());
    energy -= drowning;

    // 6) BERE: l'acqua cala sempre; dentro una pozza si beve
    water -= C::WATER_LOSS * w.water_mult * dry_k * (biofilm ? C::BIOFILM_WATER : 1.0) * exposed() *
             (ground == G_MUD ? C::MUD_WATER : 1.0);
    bool was = drinking;
    drinking = w.in_pond(x, y) || river_in;
    if (drinking && !was && water < 0.6) log(w.tick, "arriva a una pozza e beve");
    if (drinking) {
        if (!water_mem || water < 0.5) water_mem = w.nearest_pond(x, y);       // se la ricorda
        water = std::min(1.0, water + C::WATER_DRINK * (w.bio.frozen ? C::FROZEN_DRINK : 1.0));
    }
    if (water <= 0) {
        water = 0.0;
        energy -= C::THIRST_DAMAGE;        // disidratazione
    }

    // 7) MORIRE
    if (energy <= 0) {
        if (water <= 0) die("sete");
        else if (drowning > 0) die("annegato");        // sfinito nell'acqua: annega
        else if (predator()) die("fame");
        else if (!skf(w)) starve(w);                   // (o CANNIBALISMO: ha mangiato una sorella)
    } else if (age > lifespan()) die("vecchiaia");
}

// Guarda nella direzione k (di 8): se c'è un fiume, parte per attraversarlo
bool Bacterium::venture_found(World &w, int k) {
    double a = k * PI / 4;
    for (int r = 60; r <= C::RIVER_LOOK; r += 80) {
        if (!w.river_at(x + std::cos(a) * r, y + std::sin(a) * r)) continue;
        explore = venture = I(C::RIVER_VENTURE_TICKS);
        explore_dir = a;
        log(w.tick, "nuotatore in forze: parte per attraversare il fiume");
        return true;
    }
    return false;
}

// Un vegetariano senza energia va in LETARGO invece di morire; se intorno non
// c'è proprio cibo può diventare SPORA
void Bacterium::starve(World &w) {
    energy = 0.0;
    dormant = 1;
    if (w.env.chemo_at(x, y) < C::SPORE_FOOD &&
        rnd() < gene(G_sporulation) * (water < 0.2 ? C::DRY_SPORE : 1.0) * (hunger > 0.8 ? C::STARVE_SPORE : 1.0)) {
        spore = true;
        spore_age = 0;
        infected = 0;
        fruit = neighbors >= C::FRUIT_MIN;             // CORPO FRUTTIFERO
        germ_k = uniform(1 - C::GERM_SPREAD, 1 + C::GERM_SPREAD);
        log(w.tick, "senza cibo né energia diventa spora");
    } else log(w.tick, "senza energia, va in letargo");
}

void Bacterium::river(World &w) {
    if (w.river_at(x, y)) {
        double sw = swim_power();
        Point f = w.flow_at(x, y);
        double drift = C::RIVER_FLOW * (1.0 - sw) * w.move_scale;
        x += f.x * drift;
        y += f.y * drift;
        bounce_walls();
        double tired = std::max(0.0, 1.0 - sw / C::SWIM_FULL);
        drowning = C::RIVER_COST * tired * tired;
        if (venture) {
            // TRAVERSATA: in acqua nuota di traverso alla corrente, verso l'altra riva
            double px = -f.y, py = f.x;
            if (std::cos(explore_dir) * px + std::sin(explore_dir) * py < 0) {
                px = -px;
                py = -py;
            }
            explore_dir = std::atan2(py, px);
        }
        if (!river_in) {
            river_in = RiverEntry{x, y, f.x, f.y};
            log(w.tick, sw >= C::SWIM_SAFE ? "entra nel fiume e nuota"
                                           : "entra nel fiume: la corrente lo trascina");
        }
        return;
    }
    if (river_in) {
        // uscito: se si è spostato di traverso alla corrente più di mezzo fiume,
        // ha attraversato
        const RiverEntry &e = *river_in;
        if (std::fabs((x - e.x) * -e.fy + (y - e.y) * e.fx) > C::RIVER_WIDTH * 0.7) {
            crossed++;
            venture = std::min(venture, I(C::RIVER_VENTURE_AFTER));     // arrivato: si guarda intorno
            river_skill = std::min(1.0, river_skill + C::RIVER_SKILL_GAIN);
            w.river_crossings++;
            w.natura.first_crossing(colony);
            log(w.tick, "attraversa il fiume!");
        }
        river_in.reset();
    }
    drowning = 0.0;
}

// Bordi del campo: rimbalza
void Bacterium::bounce_walls() {
    const double r = radius;
    if (x < r) {
        x = r;
        vx = std::fabs(vx);
        heading = PI - heading;
    } else if (x > C::WORLD_W - r) {
        x = C::WORLD_W - r;
        vx = -std::fabs(vx);
        heading = PI - heading;
    }
    if (y < r) {
        y = r;
        vy = std::fabs(vy);
        heading = -heading;
    } else if (y > C::WORLD_H - r) {
        y = C::WORLD_H - r;
        vy = -std::fabs(vy);
        heading = -heading;
    }
}

// Cibo vicino: guarda sotto di sé e in 8 direzioni fino alla sua vista
std::optional<Bacterium::FoodMemory> Bacterium::food_in_sight(World &w) const {
    std::optional<FoodMemory> best;
    double here = w.food_at(x, y);
    if (here >= C::DORMANCY_FOOD_WAKE) best = FoodMemory{x, y, w.tick, here};
    double view = is_sentinel() ? C::SENTINEL_VIEW : C::VEG_VIEW;
    for (int k = 0; k < 8; k++) {
        double a = k * PI / 4;
        for (double d : {view / 2, view}) {
            double px = x + std::cos(a) * d, py = y + std::sin(a) * d, f = w.food_at(px, py);
            if (f >= C::DORMANCY_FOOD_WAKE && (!best || f > best->amount)) best = FoodMemory{px, py, w.tick, f};
        }
    }
    return best;
}

// SONNO CHE CONSOLIDA: rivive un ricordo importante e ne rafforza la lezione
// (premiata se era andata bene, punita se era andata male)
void Bacterium::dream() {
    if (episodes.empty()) return;
    const Episode &e = choice(episodes);
    genome->brain.learn(e.trace, e.reward * C::SLEEP_GAIN);
}

// Tiene i ricordi con la ricompensa (o la punizione) più forte
void Bacterium::remember(double adv, const Trace &t) {
    if (std::fabs(adv) < C::EPISODE_MIN) return;
    if (episodes.size() >= static_cast<size_t>(C::EPISODES)) {
        size_t weakest = 0;
        for (size_t k = 1; k < episodes.size(); k++)
            if (std::fabs(episodes[k].reward) < std::fabs(episodes[weakest].reward)) weakest = k;
        if (std::fabs(episodes[weakest].reward) >= std::fabs(adv)) return;
        episodes.erase(episodes.begin() + static_cast<long>(weakest));
    }
    episodes.push_back({adv, t});
}

void Bacterium::wake_up() {
    spore = false;
    dormant = 0;
    energy = C::DORMANCY_WAKE_ENERGY * max_energy();
}

// CANNIBALISMO PRIMA DELLA SPORA (Bacillus subtilis): invece di fermarsi, il
// batterio affamato uccide una sorella della sua colonia che non ha ancora
// deciso e ne prende l'energia
bool Bacterium::skf(World &w) {
    if (gene(G_sporulation) < 0.3 || rnd() > C::SKF_CHANCE * gene(G_sporulation)) return false;
    for (Bacterium *o : crowd) {
        if (o->alive && o->colony == colony && !o->predator() && !o->spore && !o->dormant &&
            o->energy > 0.2 * o->max_energy() && o->gene(G_sporulation) < gene(G_sporulation)) {
            double take = o->energy * C::SKF_TAKE;
            o->energy = 0.0;
            o->die("cannibalismo (SKF)");
            energy = take;
            log(w.tick, fmt("affamato, uccide la sorella #%d e ne prende l'energia", o->id));
            w.natura.counts.add("cannibalismo prima della spora");
            return true;
        }
    }
    return false;
}

// --- CACCIARE -------------------------------------------------------------------

bool Bacterium::can_eat(const Bacterium &prey) const {
    // in branco si possono catturare prede più grandi
    double ratio = C::PREY_SIZE_RATIO + C::PACK_SIZE_BONUS * pack;
    return predator() && alive && prey.alive && &prey != this &&
           (C::SPORE_EDIBLE != 0 || !prey.spore)       // anche in letargo profondo (spora) si mangia
           && !(prey.predator() && is_kin(prey))       // i parenti non si mangiano
           && !fooled_by(prey)                         // crede che sia morto
           && (!prey.predator() || cannibal())         // solo i cannibali mangiano carnivori
           && digest == 0 && prey.bulk() <= radius * ratio;
}

// Mangia un pezzo di cadavere (ogni tick finché lo tocca)
void Bacterium::scavenge(Corpse &c) {
    double bite = std::min(c.energy, C::SCAVENGE_RATE * radius);
    c.energy -= bite;
    feed(bite * scavenge_skill());
}

// Inghiotte la preda e restituisce l'energia ottenuta (una parte verrà divisa
// con i compagni dal mondo). I predatori specializzati rendono di più.
double Bacterium::devour(Bacterium &prey) {
    double gain = (std::max(prey.energy, 0.0) + C::PREY_BIOMASS * prey.radius * prey.radius) *
                  C::PREDATION_EFFICIENCY * hunt_skill();
    digest = I(C::CARNIVORE_DIGEST);
    kills++;
    prey.die("predato");
    return gain;
}

void Bacterium::feed(double amount) {
    meat += amount;
    energy = std::min(energy + amount, max_energy());
    satiety = std::min(1.0, satiety + C::SATIETY_GAIN * amount / max_energy());
}

// --- CORPI MORBIDI ---------------------------------------------------------------

// Un urto: la membrana rientra dove è stata toccata
void Bacterium::dent(double angle, double depth) {
    const double at = pymod(angle - heading, TAU) / TAU * SOFT_N;
    const float v = static_cast<float>(-C::SOFT_DENT * std::min(depth, 0.3));
    for (int k = -2; k <= 2; k++) {
        const int n = (static_cast<int>(at + 0.5) + k + SOFT_N) % SOFT_N;
        const double d = at - (std::floor(at + 0.5) + k);
        soft_v[n] += v * static_cast<float>(std::exp(-d * d * 0.6));
    }
    wobbling = true;
}

void Bacterium::soften() {
    // nuotando veloce il corpo si allunga
    const double stretch = std::min(1.0, std::hypot(vx, vy) / 2.0) * C::SOFT_STRETCH;
    if (!wobbling && stretch < 0.02) return;
    static const std::array<float, SOFT_N> AXIS = [] {
        std::array<float, SOFT_N> a{};
        for (int k = 0; k < SOFT_N; k++) a[k] = static_cast<float>(std::cos(2 * TAU * k / SOFT_N));
        return a;
    }();
    const float spring = static_cast<float>(clamp(C::SOFT_SPRING, 0.001, 0.4)), s = static_cast<float>(stretch);
    const float wave = static_cast<float>(clamp(C::SOFT_WAVE, 0, 0.3));
    const float slip = static_cast<float>(1 - clamp(C::SOFT_DAMPING, 0.01, 1));
    float mean = 0, top = 0;
    for (int k = 0; k < SOFT_N; k++) {
        const float side = soft[(k + 1) % SOFT_N] + soft[(k + SOFT_N - 1) % SOFT_N] - 2 * soft[k];
        soft_v[k] = (soft_v[k] - spring * (soft[k] - s * AXIS[k]) + wave * side) * slip;
    }
    for (int k = 0; k < SOFT_N; k++) mean += (soft[k] += soft_v[k]) / SOFT_N;
    for (int k = 0; k < SOFT_N; k++) {
        soft[k] = clamp(soft[k] - mean, -0.45, 0.45);          // il volume non cambia: rientra qui, sporge là
        top = std::max({top, std::fabs(soft[k]), 4 * std::fabs(soft_v[k])});
    }
    wobbling = top > 0.004f;
}

// --- MOLTIPLICARSI -----------------------------------------------------------------

bool Bacterium::can_divide() const {
    return alive && !infected && !dormant && !bdello && cooldown == 0 &&
           radius >= gene(G_division_size) * bio_divsize && energy >= C::DIVISION_MIN_ENERGY &&
           !soma && !filament && !persister                   // SOS e persistenti
           && (!omnivore() || meat >= C::OMNI_MEAT_TO_DIVIDE)    // il vegetale basta solo per vivere
           && water >= C::DIV_WATER_MIN              // niente divisione senz'acqua
           && neighbors - (body_size - 1) < C::CONTACT_INHIBIT;        // inibizione da contatto
}

// Scissione binaria: due figlie con metà energia e metà area ciascuna. Ogni
// figlia riceve una copia del genoma che può mutare (di più se c'è carestia).
std::array<BacteriumPtr, 2> Bacterium::divide(bool starving, bool hard_times) {
    // COSTO DELLA COPIA DEL DNA: ogni gene costoso alto la rende più cara
    int heavy = 0;
    for (Gene g : COSTLY_GENES) heavy += gene(g) > 0.6;
    double half = (energy + reserve - C::DIVISION_COST - C::GENOME_COST * heavy) / 2.0;
    double r = std::max(C::MIN_RADIUS, radius / std::sqrt(2.0));
    double ox = std::cos(heading) * r, oy = std::sin(heading) * r;
    // MUTAZIONI: ceppi mutatori, stress recente (SOS) e UV di mezzogiorno
    double rate = (1.0 + C::MUTATOR_BOOST * gene(G_mutator)) * (stressed > 0 ? 1.5 : 1.0) *
                  (uv && gene(G_pigment) < 0.5 ? C::UV_MUTATION : 1.0);
    double split = uniform(-C::ASYM_SPLIT, C::ASYM_SPLIT);       // DIVISIONE ASIMMETRICA
    std::array<BacteriumPtr, 2> out;
    for (int k = 0; k < 2; k++) {
        double sign = k == 0 ? 1 : -1;
        auto d = std::make_shared<Bacterium>(
            x + sign * ox, y + sign * oy, std::make_shared<Genome>(genome->mutated(starving, hard_times, rate)),
            half * (1 + sign * split), r, generation + 1, heading + (sign > 0 ? 0 : PI));
        // POLO VECCHIO: la prima figlia eredita il polo vecchio e vive un po' meno
        if (sign > 0) d->pole_age = pole_age + 1;
        // CELLULE PERSISTENTI: scommessa sul futuro
        if (rnd() < C::PERSISTER_RATE * (1 + (stressed > 0 ? C::STRESS_PERSIST : 0.0)) && !d->predator())
            d->persister = C::PERSISTER_TICKS;
        // MEMORIA EPIGENETICA
        d->fear = fear * C::EPIGENETIC;
        d->hunger = hunger * C::EPIGENETIC;
        d->crispr = crispr;                          // la memoria CRISPR è nel DNA
        // VARIAZIONE DI FASE: la capsula si accende o si spegne
        if (rnd() < C::PHASE_VAR) d->genome->genes[G_capsule] = d->gene(G_capsule) < 0.5 ? 0.8 : 0.05;
        d->prophage = prophage;                      // il profago è nel DNA
        d->hybrid_far = hybrid_far;
        // MUTAZIONI LETALI: con tante mutazioni a volte la figlia non è vitale
        if (rate > 1.5 && rnd() < C::LETHAL_MUTATION * (rate - 1.0) / (C::MUTATOR_BOOST + 1)) d->die("non vitale");
        d->cooldown = C::DIVISION_COOLDOWN;
        d->water = water;
        d->species = species;
        if (!d->predator()) d->food_mem = food_mem;  // la mappa mentale passa alle figlie
        d->water_mem = water_mem;
        d->trust = trust;                            // e anche la reputazione degli altri
        d->trap = trap;
        d->team = team;
        std::copy(std::begin(cells), std::end(cells), d->cells);    // la memoria lunga
        d->taste = taste;                            // i gusti imparati
        d->pref = pref;
        d->colony = colony;
        d->river_skill = river_skill * C::CULTURE_KEEP;      // chi sa nuotare lo insegna alle figlie
        out[k] = d;
    }
    alive = false;
    cause = "divisione";
    return out;
}
