#include "natura.h"

#include "world.h"

static Field bump(int ew, int eh, int ci, int cj, double radius) {
    Field f(ew, eh);
    for (int i = 0; i < ew; i++)
        for (int j = 0; j < eh; j++)
            f(i, j) = std::exp(-((i - ci) * (i - ci) + (j - cj) * (j - cj)) / (2 * radius * radius));
    return f;
}

void Natura::reset() {
    Environment &env = w.env;
    const int ew = env.ew, eh = env.eh;
    // AZOTO: un po' diverso da zona a zona
    nitrogen = Field(ew, eh);
    for (double &v : nitrogen.a) v = clamp(C::N_BASE + 0.25 * (rnd() - 0.5), 0.05, 1.0);
    salt = quench_max = Field(ew, eh);
    quench_col = Grid<int>(ew, eh);
    quench_sum.clear();
    bdellos.clear();
    bdello_next = C::BDELLO_FIRST;
    counts = {};
    news.clear();
    records.clear();
    // SALINA: una zona salata
    int si = randrange(ew), sj = randrange(eh);
    salt_base = bump(ew, eh, si, sj, C::SALINA_RADIUS);
    for (double &v : salt_base.a) v *= C::SALINA_SALT;
    // SORGENTE CALDA: alza la temperatura di base, porta ferro e zolfo
    int hi = randrange(ew), hj = randrange(eh);
    sulfur = bump(ew, eh, hi, hj, C::HOT_SPRING_RADIUS);
    for (int c = 0; c < sulfur.size(); c++) {
        double s = sulfur.a[c];
        env.temp_base.a[c] = clamp(env.temp_base.a[c] + C::HOT_SPRING_HEAT * s, 0.0, 1.0);
        w.bio.iron.a[c] = clamp(w.bio.iron.a[c] + C::HOT_SPRING_IRON * s, 0.0, 1.0);
        sulfur.a[c] = C::SULFUR_MAX * s;
    }
    env.temp = env.temp_base;
    wind_dir = uniform(0, TAU);
    wind_season = 0;
    crossed_cols.clear();
    sp_frac.clear();
    shannon = 0;
    spread_moisture();
    moist_now = moisture;
}

void Natura::note(std::string text) {
    news.emplace_back(w.tick, std::move(text));
    if (news.size() > static_cast<size_t>(C::NEWS_KEEP)) news.erase(news.begin());
}

void Natura::first_crossing(int colony) {
    if (crossed_cols.insert(colony).second)
        note(w.colonies.name(colony) + " attraversa un fiume per la prima volta!");
}

// UMIDITÀ: 1 sulle pozze e sui fiumi, cala con la distanza
void Natura::spread_moisture() {
    const int ew = w.env.ew, eh = w.env.eh;
    wet = Field(ew, eh);
    for (int c = 0; c < wet.size(); c++) wet.a[c] = w.bio.river_cells.a[c];
    for (const Pond &p : w.ponds) {
        CellPos c = w.env.cell(p.x, p.y);
        wet(c.i, c.j) = 1.0;
    }
    Field m = wet;
    for (int n = 0; n < C::MOIST_SPREAD; n++) {
        // si allarga di una cella a ogni passo, calando un po'
        const Field old = m;
        for (int i = 0; i < ew; i++)
            for (int j = 0; j < eh; j++) {
                double d = old(i, j);
                if (i > 0) d = std::max(d, old(i - 1, j));
                if (i < ew - 1) d = std::max(d, old(i + 1, j));
                if (j > 0) d = std::max(d, old(i, j - 1));
                if (j < eh - 1) d = std::max(d, old(i, j + 1));
                m(i, j) = std::max(old(i, j), d * C::MOIST_DECAY);
            }
    }
    for (double &v : m.a) v = clamp(v, 0.0, 1.0);
    moisture = m;
}

// Ogni ENV_UPDATE_EVERY tick: azoto, umidità, sale, spegnitori, vento
void Natura::update(const std::vector<Located> &bac, double k) {
    Biology &bio = w.bio;
    const int cells = nitrogen.size(), eh = nitrogen.h;
    if (pymod(w.tick, C::MOIST_EVERY) < k) spread_moisture();
    moist_now = moisture;
    const bool rain = w.event_is(Event::Rain);
    if (rain || w.event_is(Event::Flood))
        for (double &v : moist_now.a) v = std::max(v, 0.9);
    if (bio.dawn)
        for (double &v : moist_now.a) v = std::min(1.0, v + C::DEW_MOIST);
    // SALE: salina fissa + rive delle pozze che evaporano d'estate
    Field shore = blur(wet);
    for (int c = 0; c < cells; c++)
        salt.a[c] = salt_base.a[c] + C::POND_SALT * std::max(0.0, bio.season) * shore.a[c] * 3;
    // AZOTO: si consuma dove si cresce, torna piano; i fissatori lo aggiungono
    // BETA-LATTAMASI: i resistenti distruggono le tossine della zona
    Field use(nitrogen.w, eh), fix = use, deg = use;
    double fixed = 0;
    for (const Located &l : bac) {
        const Bacterium &b = *l.b;
        if (b.dormant || b.spore) continue;
        use(l.i, l.j) += C::N_USE * k;
        double eff = std::max(1.0 - bio.oxygen(l.i, l.j), b.biofilm ? 1.0 : 0.0);    // nitrogenasi: niente ossigeno
        double f = b.gene(G_nfix) * eff * C::N_FIX * k;
        fix(l.i, l.j) += f;
        fixed += f;
        deg(l.i, l.j) += b.gene(G_resistance) * C::TOXIN_DEGRADE * k;
    }
    if (!bac.empty()) counts.add("azoto fissato", fixed);
    for (int c = 0; c < cells; c++) {
        double n = nitrogen.a[c];
        nitrogen.a[c] = clamp(n - use.a[c] + fix.a[c] + C::N_REGEN * (C::N_BASE - n) * k + (rain ? C::N_RAIN : 0.0),
                              0.0, 1.0);
        w.env.toxin.a[c] = std::max(0.0, w.env.toxin.a[c] - deg.a[c]);
    }
    if (bio.noon)          // RAGGI UV contro i fagi
        for (double &v : w.env.phage.a) v *= 1.0 - C::UV_PHAGE;
    // SPEGNITORI DI QUORUM: per ogni cella la colonia che spegne di più (si
    // sommano solo le celle dove c'è qualcuno)
    if (!bac.empty()) {
        const int nc = static_cast<int>(w.colonies.list.size());
        quench_sum.assign(static_cast<size_t>(nc) * cells, 0.0);
        quench_max.fill(0);
        quench_col.fill(0);
        for (const Located &l : bac)
            if (!l.b->dormant && !l.b->spore)
                quench_sum[(static_cast<size_t>(l.i) * eh + l.j) * nc + l.b->colony] += l.b->gene(G_quench);
        for (const Located &l : bac) {
            const double *q = &quench_sum[(static_cast<size_t>(l.i) * eh + l.j) * nc];
            const double *top = std::max_element(q, q + nc);
            quench_max(l.i, l.j) = *top;
            quench_col(l.i, l.j) = static_cast<int>(top - q);
        }
    }
    // VENTO DI STAGIONE: cambia direzione a ogni stagione
    int season = I(pymod(w.tick, C::SEASON_LENGTH) / C::SEASON_LENGTH * 4);
    if (season != wind_season) {
        wind_season = season;
        wind_dir += gauss(C::WIND_SEASON_TURN, 0.5);
    }
    // VENTO: solleva qualche spora e la porta lontano
    for (const Located &l : bac) {
        Bacterium &b = *l.b;
        if (!b.spore || rnd() >= C::WIND_CHANCE * k) continue;
        double a = wind_dir + gauss(0, 0.5), d = uniform(C::WIND_MIN, C::WIND_MAX);
        b.x = clamp(b.x + std::cos(a) * d, 5, C::WORLD_W - 5);
        b.y = clamp(b.y + std::sin(a) * d, 5, C::WORLD_H - 5);
        counts.add("spore nel vento");
        b.log(w.tick, fmt("la spora è portata dal vento a %.0f px", d));
    }
}

// Fattori e danni per il batterio (dopo Biology::cell). Restituisce il danno.
double Natura::cell(Bacterium &b, int i, int j, double k) {
    Environment &env = w.env;
    const double T = env.temp(i, j);
    double dmg = 0.0;
    // AZOTO e LEGGE DEL MINIMO (con il ferro calcolato da biology.cpp)
    const double nfac = C::N_MIN_GROWTH + (1 - C::N_MIN_GROWTH) * std::min(1.0, nitrogen(i, j) / C::N_BASE);
    const double iron = b.iron_f;
    b.bio_grow *= std::min(nfac, iron) / std::max(iron, 1e-6);
    // UMIDITÀ ed EVAPORAZIONE
    const double moist = moist_now(i, j);
    b.bio_speed *= C::MOIST_MIN_SPEED + (1 - C::MOIST_MIN_SPEED) * moist;
    b.dry_k = (1 + C::EVAPORATION * std::max(0.0, T - 0.5) * 2) * (1 - C::GRAM_DRY * b.gene(G_gram)) *
              (1 - C::CAPSULE_DRY * b.gene(G_capsule)) * (1 - C::MOIST_SAVE * moist);
    b.bio_speed *= 1 - C::CAPSULE_SLOW * b.gene(G_capsule);        // CAPSULA: rallenta
    // CHEMIOLITOTROFI: energia dallo zolfo
    if (b.gene(G_sulfur) > 0.1 && sulfur(i, j) > 0.05)
        b.energy = std::min(b.max_energy(), b.energy + C::SULFUR_GAIN * b.gene(G_sulfur) * sulfur(i, j) * k);
    // RESISTENZA REGOLATA: senza minacce si spegne in parte
    b.res_k = env.toxin(i, j) > 0.05 || env.phage(i, j) > 0.5 ? 1.0 : C::INDUCIBLE_SAVE;
    // ONDE DI POTASSIO nel biofilm affamato
    if (b.biofilm && env.chemo(i, j) < C::BIOFILM_FOOD * 2) b.bio_metab *= C::K_WAVE_SAVE;
    // TASSIE: azoto (se è l'azoto a mancare), sale, umido (se ha sete)
    const int i0 = std::max(i - 1, 0), i1 = std::min(i + 1, nitrogen.w - 1);
    const int j0 = std::max(j - 1, 0), j1 = std::min(j + 1, nitrogen.h - 1);
    double bx = b.has_bias ? b.bias_x : 0.0, by = b.has_bias ? b.bias_y : 0.0;
    if (nfac < iron) {
        bx += C::N_TAXIS * (nitrogen(i1, j) - nitrogen(i0, j));
        by += C::N_TAXIS * (nitrogen(i, j1) - nitrogen(i, j0));
    }
    const double s = salt(i, j);
    if (s > 0.05 && b.gene(G_osmo) < 0.5) {
        bx -= C::SALT_TAXIS * (salt(i1, j) - salt(i0, j));
        by -= C::SALT_TAXIS * (salt(i, j1) - salt(i, j0));
    }
    if (b.water < 0.5) {
        bx += C::MOIST_TAXIS * (moist_now(i1, j) - moist_now(i0, j));
        by += C::MOIST_TAXIS * (moist_now(i, j1) - moist_now(i, j0));
    }
    if (bx != 0 || by != 0) {
        b.has_bias = true;
        b.bias_x = bx;
        b.bias_y = by;
    }
    // SALE
    if (s > b.gene(G_osmo) && !b.predator()) dmg += C::SALT_DAMAGE * (s - b.gene(G_osmo)) * k;
    // ANTIBIOTICI: i Gram-positivi soffrono di più
    if (w.event_is(Event::Antibiotics) && !b.persister) dmg += C::ANTIBIOTIC_GRAM * b.gene(G_gram) * k;
    // ACCLIMATAZIONE e SHOCK DA FREDDO
    if (!b.has_acclim) {
        b.has_acclim = true;
        b.acclim = T;
    }
    if (T < b.acclim - C::COLD_SHOCK && b.cold_shock <= 0) {
        b.cold_shock = C::COLD_SHOCK_TICKS;
        counts.add("shock da freddo");
    }
    b.acclim += (T - b.acclim) * C::ACCLIM_RATE * k;
    b.temp_shift = clamp(b.acclim - b.gene(G_temp_opt), -C::ACCLIM_MAX, C::ACCLIM_MAX);
    if (b.cold_shock > 0) {
        b.cold_shock -= k;
        b.bio_speed *= C::COLD_SHOCK_SPEED;
    }
    // FASE STAZIONARIA (RpoS)
    b.starve_t = b.hunger > C::RPOS_HUNGER ? b.starve_t + k : 0;
    bool was = b.rpos;
    b.rpos = b.starve_t > C::RPOS_TICKS;
    if (b.rpos) {
        b.bio_metab *= C::RPOS_METAB;
        b.bio_grow *= C::RPOS_GROWTH;
        if (!was) {
            b.log(w.tick, "fame lunga: entra in fase stazionaria (più robusto)");
            counts.add("fase stazionaria");
        }
    }
    // CONVERSIONE LISOGENICA e INDUZIONE DEL PROFAGO
    if (b.prophage) {
        b.bio_yield *= 1 + C::LYSO_BONUS;
        double p = C::PROPHAGE_SPONT + (b.filament || b.uv || b.stressed > 0 ? C::PROPHAGE_INDUCE : 0.0);
        if (rnd() < p * k) {
            env.phage(i, j) += C::PHAGE_BURST;
            w.add_food(b.x, b.y, C::LYSIS_FOOD, 1);
            b.log(w.tick, "il profago si risveglia: la cellula esplode liberando fagi");
            b.die("profago");
            counts.add("profagi indotti");
            return dmg;
        }
    }
    // CORPI FRUTTIFERI: con la fame, in quorum, ci si raduna
    if (!b.predator() && b.quorum && b.hunger > C::FRUIT_HUNGER && !b.biofilm && env.chemo(i, j) < 0.1) {
        const Colony &col = w.colonies.list[b.colony];
        double dx = col.cx - b.x, dy = col.cy - b.y, d = std::hypot(dx, dy);
        if (30 < d && d < C::FRUIT_RANGE) {
            b.bias_x = (b.has_bias ? b.bias_x : 0.0) + dx / d * C::FRUIT_PULL;
            b.bias_y = (b.has_bias ? b.bias_y : 0.0) + dy / d * C::FRUIT_PULL;
            b.has_bias = true;
        }
    }
    // COMPETENZA e TRASFORMAZIONE dal DNA dei morti
    if (!b.predator() && b.hunger > C::COMPETENCE_HUNGER && !w.corpses.empty() && rnd() < C::TRANSFORM_CHANCE * k) {
        for (auto &c : w.corpses) {
            double dx = c->x - b.x, dy = c->y - b.y;
            if (dx * dx + dy * dy >= C::TRANSFORM_RANGE * C::TRANSFORM_RANGE) continue;
            Gene g = choice(HGT_GENES);
            b.genome->genes[g] = c->genes[g];
            counts.add("trasformazioni");
            b.log(w.tick, fmt("prende DNA da un cadavere (gene %s)", GENES[g].name));
            break;
        }
    }
    return dmg;
}

void Natura::syringe(Bacterium &a, Bacterium &b) {
    if (rnd() >= C::T6SS_FIRE * a.gene(G_t6ss)) return;
    b.energy -= C::T6SS_DAMAGE;
    counts.add("colpi di siringa");
    if (b.energy <= 0 && b.alive && !b.dormant) {
        b.die("siringa T6SS");
        a.log(w.tick, fmt("uccide #%d con la siringa molecolare", b.id));
    }
}

void Natura::step() {
    if (w.tick >= bdello_next && !w.arena && !w.bacteria.empty()) {
        if (bdellos.size() < C::BDELLO_MIN) {
            const Bacterium &b = *choice(w.bacteria);
            for (int n = 0; n < C::BDELLO_ARRIVE; n++) {
                double a = uniform(0, TAU);
                bdellos.push_back({b.x + std::cos(a) * C::BDELLO_ARRIVE_DIST, b.y + std::sin(a) * C::BDELLO_ARRIVE_DIST,
                                   a + PI, C::BDELLO_LIFE});
            }
            note(fmt("arrivano %d Bdellovibrio", I(C::BDELLO_ARRIVE)));
            counts.add("Bdellovibrio arrivati", C::BDELLO_ARRIVE);
        }
        bdello_next = w.tick + C::BDELLO_EVERY;
    }
    // prede dentro le quali c'è un Bdellovibrio
    for (auto &b : w.bacteria) {
        if (!b->bdello || --b->bdello > 0 || !b->alive) continue;
        b->die("Bdellovibrio");
        counts.add("uccisi dal Bdellovibrio");
        for (int n = 0; n < C::BDELLO_BURST; n++)
            if (bdellos.size() < C::BDELLO_MAX) {
                double a = uniform(0, 6.283);
                bdellos.push_back({b->x, b->y, a, C::BDELLO_LIFE});
            }
    }
    if (bdellos.empty()) return;
    static thread_local Buckets<Bacterium *> grid;
    grid.reset(C::WORLD_W, C::WORLD_H, C::BDELLO_VIEW);
    for (auto &b : w.bacteria)
        if (b->alive && !b->spore && !b->bdello) grid.add(b->x, b->y, b.get());
    std::vector<Bdello> keep;
    for (Bdello p : bdellos) {
        const int gx = grid.key(p.x), gy = grid.key(p.y);
        Bacterium *best = nullptr;
        double bd = C::BDELLO_VIEW * C::BDELLO_VIEW;
        for (int dx = -1; dx <= 1; dx++)
            for (int dy = -1; dy <= 1; dy++)
                if (auto *cell = grid.at(gx + dx, gy + dy))
                    for (Bacterium *b : *cell) {
                        double d2 = (b->x - p.x) * (b->x - p.x) + (b->y - p.y) * (b->y - p.y);
                        if (d2 < bd && b->gene(G_gram) < C::GRAM_POSITIVE) {
                            best = b;
                            bd = d2;
                        }
                    }
        if (!best) p.heading += gauss(0, 0.3);
        else if (bd < (best->radius + 2) * (best->radius + 2)) {
            // attacco: la capsula a volte resiste
            if (rnd() < C::CAPSULE_BDELLO * best->gene(G_capsule)) p.heading += PI;
            else if (!best->bdello) {
                best->bdello = I(C::BDELLO_TICKS);
                best->log(w.tick, "un Bdellovibrio entra nella cellula (bdelloplasto)");
                counts.add("bdelloplasti");
                continue;                    // il Bdellovibrio è dentro
            }
        } else p.heading = std::atan2(best->y - p.y, best->x - p.x);
        const double sp = C::BDELLO_SPEED * w.move_scale * (w.terrain.at(p.x, p.y) == G_GEL ? C::GEL_SPEED : 1.0);
        p.x += std::cos(p.heading) * sp;
        p.y += std::sin(p.heading) * sp;
        if (!(0 < p.x && p.x < C::WORLD_W && 0 < p.y && p.y < C::WORLD_H)) {
            p.heading += PI;
            p.x = clamp(p.x, 1, C::WORLD_W - 1);
            p.y = clamp(p.y, 1, C::WORLD_H - 1);
        }
        if (--p.life > 0) keep.push_back(p);
    }
    bdellos = std::move(keep);
}

const char *const Natura::RECORD_NAMES[3] = {"più vecchio", "fiumi attraversati", "generazione"};

// Record e diversità (ogni COLONY_EVERY tick)
void Natura::observe() {
    const auto &bs = w.bacteria;
    if (bs.empty()) return;
    auto record = [&](const char *name, auto value) {
        const Bacterium *top = bs[0].get();
        for (auto &b : bs)
            if (value(*b) > value(*top)) top = b.get();
        int v = value(*top);
        Record *r = nullptr;
        for (Record &x : records)
            if (x.name == name) r = &x;
        if (v <= (r ? r->value : 0)) return;
        if (!r) {
            records.push_back({name, v, top->id, w.tick});
            return;
        }
        *r = {name, v, top->id, w.tick};
        if (w.tick > 1000 && rnd() < 0.3) note(fmt("record %s: #%d (%d)", name, top->id, v));
    };
    record(RECORD_NAMES[0], [](const Bacterium &b) { return b.age; });
    record(RECORD_NAMES[1], [](const Bacterium &b) { return b.crossed; });
    record(RECORD_NAMES[2], [](const Bacterium &b) { return b.generation; });
    // INDICE DI SHANNON sulle specie
    sp_frac.assign(w.tree.list.size() + 1, 0.0);      // (serve anche per "uccidi il vincitore")
    for (auto &b : bs) sp_frac[b->species] += 1.0;
    shannon = 0;
    for (double &f : sp_frac) {
        f /= bs.size();
        if (f > 0) shannon -= f * std::log(f);
    }
}
