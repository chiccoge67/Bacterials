#include "biology.h"

#include <map>

#include "world.h"

const std::vector<Rule> &rules() {
    static const std::vector<Rule> list = [] {
        std::vector<Rule> v = {
#define R(gruppo, titolo, descr) {gruppo, titolo, descr},
#include "migliorie.def"
#undef R
        };
        // gruppi vicini, nell'ordine in cui compaiono la prima volta
        std::map<std::string, int> first;
        for (const Rule &r : v) first.emplace(r.group, static_cast<int>(first.size()));
        std::stable_sort(v.begin(), v.end(),
                         [&](const Rule &a, const Rule &b) { return first[a.group] < first[b.group]; });
        return v;
    }();
    return list;
}

void Biology::reset() {
    const int ew = w.env.ew, eh = w.env.eh;
    oxygen = Field(ew, eh, 0.8);
    acetate = siderophore = necromone = exo[0] = exo[1] = Field(ew, eh);
    iron = w.env.landscape();
    for (double &v : iron.a) v = clamp(v * 0.6 + C::IRON_BASE * 0.7, 0.05, 1.0);
    light = 1.0;
    season = 0.0;
    frozen = dawn = noon = false;
    counts = {};
    river_cells = Mask(ew, eh);
    const int n = I(C::ENV_CELL / C::FOOD_CELL);
    for (int i = 0; i < ew * n; i++)
        for (int j = 0; j < eh * n; j++)
            if (w.river(i, j)) river_cells(i / n, j / n) = 1;
}

const char *Biology::season_name() const {
    static const char *names[] = {"primavera", "estate", "autunno", "inverno"};
    return names[I(pymod(w.tick, C::SEASON_LENGTH) / C::SEASON_LENGTH * 4) % 4];
}

void Biology::update(const std::vector<Located> &bac, double k) {
    Environment &env = w.env;
    const int cells = env.ew * env.eh;
    const double day = pymod(w.tick, C::DAY_LENGTH) / C::DAY_LENGTH;      // 0 = mezzanotte, 0.5 = mezzogiorno
    season = std::sin(TAU * w.tick / C::SEASON_LENGTH);
    // 0 di notte, 1 a mezzogiorno; d'estate il giorno è più lungo
    light = clamp(-std::cos(TAU * day) + C::DAY_LEN_SEASON * season, 0.0, 1.0);
    dawn = std::fabs(day - 0.25) < k / C::DAY_LENGTH;
    noon = std::fabs(day - 0.5) < 0.06;
    // STAGIONI: temperatura, NOTTI FREDDE e fiumi più freschi
    double shift = w.event_is(Event::IceAge) ? -C::ICE_AGE_COLD : w.event_is(Event::Heatwave) ? C::HEATWAVE_HOT : 0.0;
    for (int c = 0; c < cells; c++)
        env.temp.a[c] = clamp(env.temp_base.a[c] + C::SEASON_TEMP * season + shift - C::NIGHT_COLD * (1.0 - light) -
                                  C::RIVER_COOL * river_cells.a[c],
                              0.0, 1.0);
    frozen = season < -0.8;
    w.regrow_season = 1.0 + C::SEASON_REGROW * season;
    // pozze stagionali (solo se non c'è un evento che le ha già cambiate)
    if (w.event_is(Event::None) && pymod(w.tick, std::floor(C::SEASON_LENGTH / 24)) < k && !w.ponds_base.empty())
        w.scale_ponds(1.0 - C::POND_SEASON * season);

    Field use(env.ew, env.eh), make = use, ac = use, sd = use, cnt = use;
    Field ex[2] = {use, use};
    for (const Located &l : bac) {
        Bacterium &b = *l.b;
        ac(l.i, l.j) += b.fermented * C::ACETATE_MAKE;
        b.fermented = 0.0;
        if (b.dormant || b.spore || b.persister) continue;
        use(l.i, l.j) += b.gene(G_aerobic) * C::O2_CONSUME * k;
        make(l.i, l.j) += b.gene(G_photo) * C::O2_PHOTO * light * k;
        sd(l.i, l.j) += b.gene(G_siderophore);
        ex[0](l.i, l.j) += b.gene(G_protease);
        ex[1](l.i, l.j) += b.gene(G_lipase);
        cnt(l.i, l.j) += 1.0;
    }
    // OSSIGENO: entra dall'aria e dai fiumi, consumato da chi respira, prodotto
    // dai fotosintetici
    Field o2 = oxygen;
    for (int c = 0; c < cells; c++) {
        double o = oxygen.a[c];
        o2.a[c] = o + C::O2_SUPPLY * (1.0 - o) + C::O2_RIVER * river_cells.a[c] * (1 - o) - use.a[c] + make.a[c];
    }
    oxygen = blur(o2, I(C::O2_DIFFUSION));
    for (double &v : oxygen.a) v = clamp(v, 0.0, 1.0);
    // ACETATO: prodotto dai fermentatori, si degrada, acidifica
    for (int c = 0; c < cells; c++) ac.a[c] += acetate.a[c] * C::ACETATE_DECAY;
    acetate = blur(ac);
    for (int c = 0; c < cells; c++) env.ph.a[c] = clamp(env.ph.a[c] - C::ACETATE_ACID * acetate.a[c], 0.0, 1.0);
    // SIDEROFORI (bene pubblico) ed ESOENZIMI per cella
    siderophore = blur(sd);
    for (int e = 0; e < 2; e++)
        for (int c = 0; c < cells; c++) exo[e].a[c] = ex[e].a[c] / std::max(cnt.a[c], 1.0);
    // SEGNALI DI MORTE
    for (double &v : necromone.a) v *= C::NECROMONE_DECAY;
}

void Biology::on_death(const Bacterium &b) {
    CellPos c = w.env.cell(b.x, b.y);
    necromone(c.i, c.j) += C::NECROMONE_PER_DEATH;
    // SUICIDIO ALTRUISTA (colicine): chi produce tante batteriocine morendo le libera
    if (!b.predator() && b.gene(G_bacteriocin) > 0.6 && b.cause != "divisione" && b.cause != "predato" &&
        b.cause != "protozoo") {
        w.colonies.field[b.colony](c.i, c.j) += C::COLICIN_BURST * b.gene(G_bacteriocin);
        counts.add("colicine");
    }
}

// Calcola i fattori che il batterio userà nei prossimi tick
double Biology::cell(Bacterium &b, int i, int j, double k) {
    Environment &env = w.env;
    Colonies &cols = w.colonies;
    const double T = env.temp(i, j), food = env.chemo(i, j);
    // Q10: metabolismo e crescita dipendono dalla temperatura
    const double q = std::pow(C::Q10, (T - 0.5) * 2.0);
    double metab = q, grow = q;
    double speed = 1.0 - C::COLD_SPEED * std::max(0.0, 0.5 - T) * 2.0;
    if (T < C::COLD_DORMANCY) metab *= 0.6;
    // senescenza
    double f_age = b.age / std::max(1.0, b.lifespan());
    if (f_age > C::SENESCENCE_START)
        metab *= 1.0 + C::SENESCENCE_COST * (f_age - C::SENESCENCE_START) / (1 - C::SENESCENCE_START);
    // shock termico
    b.heat_shock = std::fabs(T - b.gene(G_temp_opt) - b.temp_shift) > C::HEAT_SHOCK;
    if (b.heat_shock) metab *= C::HEAT_SHOCK_METAB;
    // risposta stringente
    if (b.hunger > C::STRINGENT_HUNGER && food < 0.1) {
        metab *= C::STRINGENT_METAB;
        grow *= 0.5;
    }
    // ibridi tra genitori lontani
    if (b.hybrid_far) metab *= 1.0 + C::HYBRID_FAR_PENALTY;
    if (b.persister) {
        b.persister -= k;
        metab *= C::PERSISTER_METAB;
        if (b.persister <= 0) {
            b.persister = 0;
            b.log(w.tick, "la cellula persistente si risveglia");
        }
    }
    b.bio_metab = metab;
    b.bio_q = q;
    b.bio_divsize = 1.0 + C::GROWTH_LAW * std::min(1.0, food / C::FOOD_MAX);
    if (b.stressed > 0) b.stressed -= k;
    b.bio_grow = grow * (b.age < C::LAG_TICKS ? C::LAG_GROWTH : 1.0);
    int members = cols.list[b.colony].alive;
    if (members > 0 && members < C::ALLEE_MIN) b.bio_grow *= C::ALLEE_GROWTH;          // EFFETTO ALLEE
    if (b.gene(G_photo) > 0.5 && light <= 0) b.bio_metab *= C::CIRCADIAN_REST;         // OROLOGIO CIRCADIANO
    // OSSIGENO: resa della respirazione o della fermentazione
    const double o2 = oxygen(i, j), aer = b.gene(G_aerobic);
    b.bio_yield = C::FERMENT_YIELD * (1 - aer) + aer * (C::FERMENT_YIELD + C::AEROBIC_YIELD * o2) -
                  aer * C::FERMENT_YIELD * (1 - o2) * 0.5;
    double dmg = 0.0;
    if (aer < 0.2 && o2 > 0.6 && !b.predator()) dmg += C::O2_DAMAGE * (o2 - 0.6) * k;
    // CROSS-FEEDING: chi respira mangia l'acetato
    double ac = acetate(i, j);
    if (ac > 0.01 && aer > 0.5 && !b.predator() && !b.dormant) {
        double take = std::min(ac, C::ACETATE_GAIN * aer * k);
        acetate(i, j) -= take * 0.5;
        b.energy = std::min(b.max_energy(), b.energy + take * 10);
        counts.add("acetato");
    }
    // FOTOSINTESI (OMBRA: in mezzo alla folla arriva meno luce)
    if (b.gene(G_photo) > 0.1 && light > 0 && !b.dormant)
        b.energy = std::min(b.max_energy(), b.energy + C::PHOTO_GAIN * b.gene(G_photo) * light * k /
                                                           (1.0 + C::SHADE * b.neighbors));
    // UV di mezzogiorno
    b.uv = noon && !b.biofilm;
    if (b.uv) dmg += C::UV_DAMAGE * (1 - b.gene(G_pigment)) * k * (b.predator() ? C::CARNIVORE_METABOLISM : 1.0);
    // FERRO: limita la crescita; i siderofori della cella aiutano tutti
    double fe = std::min(1.0, iron(i, j) * (1 + C::IRON_GAIN_SID * std::min(1.0, siderophore(i, j) / 3)));
    b.iron_f = C::IRON_MIN_GROWTH + (1 - C::IRON_MIN_GROWTH) * fe;
    b.bio_grow *= b.iron_f;
    // ESOENZIMI condivisi e temperatura degli enzimi
    b.exo[0] = exo[0](i, j);
    b.exo[1] = exo[1](i, j);
    b.enzyme_temp = 1.0 - C::TEMP_ENZYME * std::min(1.0, std::fabs(T - b.gene(G_temp_opt)) * 2);
    // SCIAME
    b.swarmer = b.quorum && food > C::SWARM_FOOD && !b.biofilm && !b.predator();
    if (b.swarmer) speed *= C::SWARM_SPEED;
    // matrice del biofilm di altre colonie (si legge dal segnale di quorum)
    const int nc = static_cast<int>(cols.list.size());
    if (!b.biofilm && env.signal(i, j) > C::QUORUM_THRESHOLD * 2 && cols.field[b.colony](i, j) < 0.5) {
        double top = 0;
        for (int c = 0; c < nc; c++) top = std::max(top, cols.field[c](i, j));
        if (top > 2) speed *= C::EPS_SLOW;
    }
    b.bio_speed = speed;
    // TASSIE: aerotassi, termotassi, chemorepulsione
    const int i0 = std::max(i - 1, 0), i1 = std::min(i + 1, env.ew - 1);
    const int j0 = std::max(j - 1, 0), j1 = std::min(j + 1, env.eh - 1);
    const double sign = aer > 0.5 ? 1.0 : -1.0;
    double bx = sign * (oxygen(i1, j) - oxygen(i0, j)), by = sign * (oxygen(i, j1) - oxygen(i, j0));
    const double dT = b.gene(G_temp_opt) - T;
    bx += dT * (env.temp(i1, j) - env.temp(i0, j)) * 4;
    by += dT * (env.temp(i, j1) - env.temp(i, j0)) * 4;
    if (!b.predator()) {
        bx -= necromone(i1, j) - necromone(i0, j);
        by -= necromone(i, j1) - necromone(i, j0);
        if (necromone(i, j) > C::NECROMONE_AVOID * 3 && b.alarm < 0.3) {
            b.alarm = 0.35;                // allarme chimico: tanto odore di morte qui
            b.alarm_x = b.x + uniform(-20, 20);
            b.alarm_y = b.y + uniform(-20, 20);
            b.alarm_hops = I(C::ALARM_HOPS);
        }
        for (int c = 0; c < nc; c++) {
            if (cols.allied(c, b.colony)) continue;
            const Field &f = cols.field[c];
            bx -= (f(i1, j) - f(i0, j)) * 0.2;
            by -= (f(i, j1) - f(i, j0)) * 0.2;
        }
    }
    b.has_bias = bx != 0 || by != 0;
    b.bias_x = bx;
    b.bias_y = by;
    // PERDITA DEL PLASMIDE delle batteriocine senza nemici intorno
    double &plasmid = b.genome->genes[G_bacteriocin];
    if (!b.predator() && plasmid > 0.05 && rnd() < 0.05) {
        bool enemy = false;
        for (int c = 0; c < nc; c++) enemy |= c != b.colony && cols.field[c](i, j) > 0.5;
        if (!enemy) {
            plasmid = std::max(0.0, plasmid - C::PLASMID_LOSS);
            if (plasmid < 0.05) plasmid = 0.0;       // plasmide perso del tutto
            if (plasmid == 0.0 && rnd() < C::TA_KILL) {
                // DIPENDENZA DAL PLASMIDE: l'antitossina finisce, la tossina resta
                b.log(w.tick, "perde il plasmide: il sistema tossina-antitossina lo uccide");
                b.die("dipendenza dal plasmide");
                w.natura.counts.add("morti per dipendenza dal plasmide");
                return dmg;
            }
        }
    }
    if (dawn) b.water = std::min(1.0, b.water + C::DEW_WATER * 50);     // RUGIADA
    b.fatigue = std::max(0.0, b.fatigue - C::FATIGUE_RECOVER * k);
    return dmg;
}
