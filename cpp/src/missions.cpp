#include "missions.h"

#include "world.h"

const std::vector<MissionInfo> MISSIONS = {
    {"L'ultima famiglia", "Di una colonia restano 6 batteri e un branco di carnivori li ha già fiutati.",
     "Porta la colonia a 60 batteri vivi", "Muri per fermare i carnivori, premi (6) per far fare figli, cibo vicino.", 1400, 30},
    {"Epidemia", "Un ceppo patogeno velenoso si sta moltiplicando in mezzo alle altre colonie.",
     "Elimina il ceppo, o alla fine tienilo sotto i 45 di partenza, senza dimezzare i sani",
     "Antibiotico: pennello tossine (4), un click = una dose. Uccide anche i sani, e chi si salva diventa resistente.", 4000, 50},
    {"L'altra riva", "Oltre il fiume c'è da mangiare, ma quasi nessuno sa nuotare.",
     "30 batteri devono attraversare il fiume", "Premia (6) i nuotatori: figlie e nipoti nuotano meglio.", 6000, 40},
    {"Equilibrio", "Prede e predatori: se uno dei due vince troppo, perdono tutti.",
     "Tieni almeno 500 vegetariani e 320 carnivori insieme per 1000 tick di fila",
     "I carnivori crescono solo se le prede bastano: premiali (6) al momento giusto.", 7000, 40},
    {"Allevatore di spirali", "Le spirali sono poche. Un bravo allevatore sa farle diventare tante.",
     "Un quarto di tutti i batteri devono essere spirali (almeno 100)", "Premia (6) le spirali, punisci (7) le altre. La forma si eredita.", 5000, 60},
    {"La grande siccità", "Le oasi sono quasi vuote, le pozze dimezzate, e la siccità dura per tutta la missione.",
     "Arriva alla fine con almeno 40 batteri vivi", "Pozze (3) e oasi (1) dove i batteri ci sono già.", 4000, 15},
};

int Missions::members(int colony) const {
    int n = 0;
    for (const auto &b : w.bacteria) n += b->alive && b->colony == colony;
    return n;
}

int Missions::time_left() const { return std::max(0, began + info().ticks - w.tick); }

int Missions::stars() const {
    if (state != Won) return 0;
    const double left = static_cast<double>(moves) / info().moves;
    return left >= 0.6 ? 3 : left >= 0.25 ? 2 : 1;
}

bool Missions::spend() {
    if (state != Running) return true;
    if (moves <= 0) return false;
    moves--;
    return true;
}

// Aggiunge n batteri di una colonia intorno a un punto, con il genoma ritoccato da `edit`
template <class F> static void settle(World &w, int colony, double x, double y, int n, double spread, F edit) {
    int species = 0;
    for (int k = 0; k < n; k++) {
        const double a = uniform(0, TAU), d = spread * std::sqrt(rnd());
        auto g = std::make_shared<Genome>(Genome::founder());
        g->genes[G_hue] = pymod(w.colonies.list[colony].hue + gauss(0, 0.01), 1.0);
        edit(*g);
        auto b = std::make_shared<Bacterium>(clamp(x + std::cos(a) * d, 10, C::WORLD_W - 10),
                                             clamp(y + std::sin(a) * d, 10, C::WORLD_H - 10), g, C::START_ENERGY,
                                             g->predator ? C::MIN_RADIUS * 1.4 : C::MIN_RADIUS * 1.1);
        b->colony = colony;
        if (!species) species = w.tree.new_species(*b, 0, w.tick);
        b->species = species;
        w.bacteria.push_back(b);
    }
    if (Species *s = w.tree.find(species)) {
        s->total = n;
        s->colony = colony;
    }
}

void Missions::start(int which) {
    w.reset();
    id = clampi(which, 0, static_cast<int>(MISSIONS.size()) - 1);
    state = Running;
    began = w.tick;
    moves = info().moves;
    held = 0;
    subject = -1;
    base = 0;
    auto crowd = [&](int per_colony) {             // le colonie sono già avviate
        for (size_t c = 0; c < w.homes.size(); c++) {
            const Point h = w.homes[c];
            const Genome mother = [&] {
                for (const auto &b : w.bacteria)
                    if (b->colony == static_cast<int>(c)) return *b->genome;
                return Genome::founder();
            }();
            settle(w, static_cast<int>(c), h.x, h.y, per_colony, 250, [&](Genome &g) {
                g.genes = mother.genes;
                g.traits = mother.traits;
            });
        }
    };
    const Point home = w.homes[0];
    switch (id) {
        case 0: {
            subject = 0;
            int left = 6;
            std::vector<BacteriumPtr> keep;
            for (auto &b : w.bacteria)
                if (b->colony != subject || left-- > 0) keep.push_back(b);
            w.bacteria = keep;
            const int pack = w.colonies.found(0.0, "predatrice").id;
            const double a = uniform(0, TAU);
            settle(w, pack, home.x + std::cos(a) * 300, home.y + std::sin(a) * 300, 12, 80, [](Genome &g) {
                g.predator = true;
                g.genes[G_diet] = 0.1;
            });
            break;
        }
        case 1:
            crowd(25);
            subject = w.colonies.found(0.83, "patogena").id;
            for (const Point &h : w.homes)
                settle(w, subject, h.x, h.y, PATHOGENS, 420, [](Genome &g) {
                    g.genes[G_bacteriocin] = 0.9;          // velenoso per gli altri...
                    g.genes[G_resistance] = 0.2;           // ...ma quasi tutto sensibile all'antibiotico
                    g.genes[G_toxin] = 0.0;
                });
            for (const auto &b : w.bacteria) base += b->colony != subject;
            break;
        case 2: crowd(12); break;
        case 3: {
            crowd(20);
            const int pack = w.colonies.found(0.0, "predatrice").id;
            for (size_t c = 0; c < w.homes.size(); c += 2)
                settle(w, pack, w.homes[c].x, w.homes[c].y + 300, 6, 80, [](Genome &g) { g.predator = true; });
            break;
        }
        case 4:
            crowd(8);
            for (size_t k = 0; k < w.bacteria.size(); k++) {       // una spirale ogni dieci, tutti gli altri bastoncini
                auto &t = w.bacteria[k]->genome->traits;
                t[T_elong] = 0.5;
                t[T_curl] = k % 10 == 0 ? 0.8 : 0.15;
            }
            break;
        default:
            crowd(30);
            for (double &f : w.food.a) f *= 0.08;          // le oasi sono già quasi vuote
            w.ponds_base = w.ponds;
            w.scale_ponds(0.5);
            w.ponds_base = w.ponds;
            w.food_dirty = true;
            break;
    }
    w.colonies.note("missione: " + std::string(info().name));
}

// ANTIBIOTICO: una dose uccide chi è intorno, tranne chi resiste; i superstiti diventano
// più resistenti (e passano la resistenza alle figlie)
int Missions::dose(double x, double y) {
    int killed = 0;
    for (auto &b : w.bacteria) {
        if (!b->alive || std::hypot(b->x - x, b->y - y) > DOSE_RADIUS) continue;
        double &resistance = b->genome->genes[G_resistance];
        if (rnd() < 0.95 * (1 - resistance) * (b->spore ? 0.1 : 1.0)) {
            b->die("tossine");
            killed++;
        } else resistance = std::min(1.0, resistance + 0.15);
    }
    return killed;
}

void Missions::finish(bool won, const std::string &why) {
    state = won ? Won : Lost;
    w.colonies.note((won ? "missione riuscita: " : "missione fallita: ") + why);
}

void Missions::step() {
    if (state != Running) return;
    if (id == 5) {                                 // la siccità non finisce mai
        if (!w.event_is(Event::Drought)) w.start_event(Event::Drought);
        w.event_ticks = 100;
    }
    if (w.tick % 5) return;
    const bool over = time_left() <= 0;
    const int population = static_cast<int>(w.bacteria.size());
    switch (id) {
        case 0: {
            const int n = members(subject);
            if (n >= 60) finish(true, "la famiglia è salva");
            else if (n == 0) finish(false, "la famiglia si è estinta");
            break;
        }
        case 1: {
            const int sick = members(subject), healthy = population - sick;
            if (sick == 0 && healthy >= base / 2) finish(true, "il ceppo patogeno è sparito");
            else if (healthy < base / 2) finish(false, "sono morti troppi batteri sani");
            else if (over && sick < PATHOGENS * static_cast<int>(w.homes.size())) finish(true, fmt("epidemia contenuta, restano %d patogeni", sick));
            break;
        }
        case 2:
            if (w.river_crossings >= 30) finish(true, "la vita è arrivata sull'altra riva");
            break;
        case 3: {
            int veg = 0;
            for (const auto &b : w.bacteria) veg += !b->predator();
            held = veg >= 500 && population - veg >= 320 ? held + 5 : 0;
            if (held >= 1000) finish(true, "prede e predatori in equilibrio");
            break;
        }
        case 4: {
            int n = 0;
            for (const auto &b : w.bacteria) n += b->shape() == Bacterium::Spiral;
            if (n >= 100 && 4 * n >= population) finish(true, "le spirali sono dappertutto");
            else if (n == 0) finish(false, "non ci sono più spirali");
            break;
        }
        default:
            if (over) finish(population >= 40, fmt("%d batteri sopravvissuti alla siccità", population));
            else if (population == 0) finish(false, "non è rimasto nessuno");
    }
    if (over && state == Running) finish(false, "tempo scaduto");
}

std::string Missions::progress() const {
    const int population = static_cast<int>(w.bacteria.size());
    switch (id) {
        case 0: return fmt("famiglia %d / 60", members(subject));
        case 1: {
            const int sick = members(subject);
            return fmt("patogeni %d   sani %d (minimo %.0f)", sick, population - sick, std::ceil(base / 2));
        }
        case 2: return fmt("traversate %d / 30", w.river_crossings);
        case 3: {
            int veg = 0;
            for (const auto &b : w.bacteria) veg += !b->predator();
            return fmt("vegetariani %d / 500   carnivori %d / 320   equilibrio %d / 1000", veg, population - veg, held);
        }
        case 4: {
            int n = 0;
            for (const auto &b : w.bacteria) n += b->shape() == Bacterium::Spiral;
            return fmt("spirali %d (servono %d)", n, std::max(100, (population + 3) / 4));
        }
        default: return fmt("vivi %d / 40", population);
    }
}
