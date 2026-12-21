"""DASHBOARD (tasto TAB): una finestra a schede sopra la simulazione, che
intanto continua a girare.

  Panoramica  numeri principali e grafici della popolazione
  Colonie     tabella delle colonie, rapporti (alleate / in guerra) e fatti
  Ecologia    cibo per tipo, cause di morte, protozoi, fiumi
  Evoluzione  valore medio di ogni gene, con la sua storia
  Parametri   cursori per cambiare le regole MENTRE la simulazione gira

I parametri cambiati valgono subito (si scrive direttamente in config) ma non
vengono salvati in config.py: al prossimo avvio si riparte dai valori di config.
"""
import pygame

import config as C

TABS = ["Panoramica", "Colonie", "Ecologia", "Evoluzione", "Biologia", "Parametri"]
BG = (12, 14, 22)
CARD = (24, 28, 42)
EDGE = (60, 70, 100)
TXT = (215, 220, 235)
DIM = (130, 140, 165)
ACCENT = (255, 210, 120)
SERIES = [(110, 200, 255), (235, 90, 90), (150, 230, 120), (240, 200, 90), (200, 150, 255),
          (255, 150, 200), (120, 230, 220), (255, 170, 90)]

# PARAMETRI MODIFICABILI: (nome in config, minimo, massimo, descrizione)
PARAMS = [
    ("FOOD_REGROW_TOTAL", 0.0, 120.0, "cibo che ricresce per tick"),
    ("FOOD_TO_ENERGY", 5.0, 120.0, "energia per unità di cibo"),
    ("BASE_METABOLISM", 0.005, 0.08, "metabolismo di base"),
    ("MOVE_COST", 0.0, 0.2, "costo del movimento"),
    ("WATER_LOSS", 0.0, 0.004, "sete: acqua persa per tick"),
    ("MUTATION_RATE", 0.0, 0.6, "probabilità di mutazione di un gene"),
    ("MUTATION_STRENGTH", 0.0, 0.3, "ampiezza delle mutazioni"),
    ("CARNIVORE_MUTATION_STRESS", 0.0, 0.2, "nascita di carnivori in carestia"),
    ("CARNIVORE_SPEED_FACTOR", 0.3, 1.2, "velocità dei carnivori"),
    ("PREDATION_EFFICIENCY", 0.1, 1.0, "energia presa dalla preda"),
    ("CATCH_REACH", 1.0, 2.0, "balzo dei carnivori"),
    ("TOXIN_DAMAGE", 0.0, 0.02, "danno delle tossine"),
    ("PHAGE_INFECT", 0.0, 0.05, "contagio dei fagi"),
    ("HGT_RATE", 0.0, 0.02, "scambio di geni a contatto"),
    ("BACTERIOCIN_DAMAGE", 0.0, 0.03, "danno delle batteriocine"),
    ("CONJ_RATE", 0.0, 0.1, "incroci tra colonie"),
    ("HYBRID_COLONY_CHANCE", 0.0, 1.0, "ibridi che fondano colonie"),
    ("RIVER_COST", 0.0, 4.0, "fatica nel fiume (annegamento)"),
    ("RIVER_FLOW", 0.0, 3.0, "corrente dei fiumi"),
    ("PROTO_SPEED", 0.0, 2.0, "velocità dei protozoi"),
    ("PROTO_GAIN", 0.0, 1.0, "energia dei protozoi per batterio"),
    ("PROTO_MAX", 0, 100, "numero massimo di protozoi"),
    ("PROTO_METABOLISM", 0.0, 1.0, "consumo dei protozoi"),
    ("HUNTER_DAMAGE", 0.0, 10.0, "forza dei cacciatori di protozoi"),
    ("LEARN_RATE", 0.0, 0.2, "velocità di apprendimento"),
    ("ENV_STRESS_COST", 0.0, 2.0, "costo di temperatura e pH sbagliati"),
]


class Dashboard:
    def __init__(self, renderer):
        self.r = renderer
        self.open = False
        self.tab = 0
        self.drag = None             # parametro trascinato
        self.defaults = {name: getattr(C, name) for name, *_ in PARAMS}
        self.changes = []            # (tick, nome, valore)
        self._sliders = []           # (rect, indice)
        self._tabs = []
        self._reset_rect = None
        self.scroll = 0

    # --- comandi --------------------------------------------------------------
    def key(self, k):
        if k in (pygame.K_TAB, pygame.K_ESCAPE):
            self.open = False
        elif k in (pygame.K_RIGHT, pygame.K_PAGEDOWN):
            self.tab = (self.tab + 1) % len(TABS)
        elif k in (pygame.K_LEFT, pygame.K_PAGEUP):
            self.tab = (self.tab - 1) % len(TABS)
        elif pygame.K_1 <= k <= pygame.K_6:
            self.tab = k - pygame.K_1

    def mouse_down(self, pos, world):
        for rect, i in self._tabs:
            if rect.collidepoint(pos):
                self.tab = i
                return
        if self._reset_rect and self._reset_rect.collidepoint(pos):
            for name, v in self.defaults.items():
                setattr(C, name, v)
            self.changes.append((world.tick, "tutti", "valori iniziali"))
            return
        for rect, i in self._sliders:
            if rect.inflate(0, 10).collidepoint(pos):
                self.drag = (rect, i)
                self._set(pos, world)
                return

    def mouse_up(self):
        self.drag = None

    def mouse_move(self, pos, world):
        if self.drag:
            self._set(pos, world)

    def _set(self, pos, world):
        rect, i = self.drag
        name, lo, hi, _ = PARAMS[i]
        f = min(1.0, max(0.0, (pos[0] - rect.x) / rect.w))
        v = lo + (hi - lo) * f
        if isinstance(self.defaults[name], int):
            v = int(round(v))
        else:
            v = float(f"{v:.4g}")
        if getattr(C, name) != v:
            setattr(C, name, v)
            if self.changes and self.changes[-1][1] == name:
                self.changes[-1] = (world.tick, name, v)
            else:
                self.changes.append((world.tick, name, v))
            self.changes = self.changes[-12:]

    # --- disegno ---------------------------------------------------------------
    def _t(self, txt, x, y, col=TXT, font=None):
        font = font or self.r.font
        self.r.screen.blit(font.render(str(txt), True, col), (x, y))
        return y + font.get_linesize()

    def _card(self, x, y, w, h, title=None):
        pygame.draw.rect(self.r.screen, CARD, (x, y, w, h), border_radius=6)
        pygame.draw.rect(self.r.screen, EDGE, (x, y, w, h), 1, border_radius=6)
        if title:
            self._t(title, x + 10, y + 6, ACCENT)
        return pygame.Rect(x + 10, y + 26, w - 20, h - 34)

    def _chart(self, rect, rows, keys, labels=None, colors=None):
        """Grafico a linee da world.history_full (lista di dizionari)."""
        scr = self.r.screen
        pygame.draw.rect(scr, (16, 18, 28), rect)
        if len(rows) < 2:
            self._t("(dati in arrivo...)", rect.x + 6, rect.y + 4, DIM, self.r.small)
            return
        top = max(1e-9, max(max(row.get(k, 0) or 0 for row in rows) for k in keys))
        n = len(rows)
        for j, k in enumerate(keys):
            col = (colors or SERIES)[j % len(colors or SERIES)]
            pts = [(rect.x + i * (rect.w - 1) / (n - 1),
                    rect.bottom - 1 - (row.get(k, 0) or 0) / top * (rect.h - 4)) for i, row in enumerate(rows)]
            pygame.draw.lines(scr, col, False, pts, 2)
            lab = (labels or keys)[j]
            last = rows[-1].get(k, 0) or 0
            self._t(f"{lab} {last:.0f}" if top > 5 else f"{lab} {last:.2f}",
                    rect.x + 6 + 150 * j, rect.y + 2, col, self.r.small)
        self._t(f"max {top:.0f}" if top > 5 else f"max {top:.2f}", rect.right - 70, rect.bottom - 14, DIM, self.r.small)

    def draw(self, world):
        scr = self.r.screen
        W, H = scr.get_size()
        scr.fill(BG)
        self._t("BACTERIALS · DASHBOARD", 16, 10, ACCENT, self.r.big)
        self._t(f"tick {world.tick}   (TAB chiude · ←/→ o 1-6 cambiano scheda · la simulazione continua)",
                330, 14, DIM)
        self._tabs = []
        x = 16
        for i, name in enumerate(TABS):
            w = self.r.font.size(name)[0] + 24
            rect = pygame.Rect(x, 40, w, 26)
            pygame.draw.rect(scr, (60, 70, 110) if i == self.tab else CARD, rect, border_radius=5)
            self._t(name, x + 12, 44, (255, 255, 255) if i == self.tab else DIM)
            self._tabs.append((rect, i))
            x += w + 6
        area = pygame.Rect(16, 76, W - 32, H - 92)
        s = world.stats()
        [self._overview, self._colonies, self._ecology, self._evolution, self._biology, self._params][self.tab](world, s, area)

    # --- schede ------------------------------------------------------------------
    def _overview(self, world, s, a):
        tiles = [("Popolazione", s["popolazione"]), ("Vegetariani", s["vegetariani"]),
                 ("Carnivori", s["carnivori"]), ("Protozoi", s["protozoi"]),
                 ("Colonie vive", s["colonie_vive"]), ("Specie vive", s["specie_vive"]),
                 ("QI colonia", "..." if s["qi"] is None else f"{s['qi']:.0f}"),
                 ("Generazione max", s.get("gen_max", 0))]
        tw = (a.w - 7 * 10) // 8
        for i, (name, v) in enumerate(tiles):
            x = a.x + i * (tw + 10)
            self._card(x, a.y, tw, 70)
            self._t(name, x + 10, a.y + 8, DIM, self.r.small)
            self._t(v, x + 10, a.y + 28, (255, 255, 255), self.r.big)
        rows = list(world.history_full)
        h = (a.h - 90) // 2
        r1 = self._card(a.x, a.y + 80, a.w, h, "Popolazione")
        self._chart(r1, rows, ["vegetariani", "carnivori", "protozoi"], ["vegetariani", "carnivori", "protozoi"],
                    [SERIES[0], SERIES[1], SERIES[4]])
        half = (a.w - 10) // 2
        r2 = self._card(a.x, a.y + 90 + h, half, h, "Colonie e specie vive")
        self._chart(r2, rows, ["colonie_vive", "specie_vive"], ["colonie", "specie"], [SERIES[5], SERIES[3]])
        r3 = self._card(a.x + half + 10, a.y + 90 + h, half, h, "Indice di intelligenza")
        self._chart(r3, rows, ["qi"], ["QI"], [SERIES[3]])

    def _colonies(self, world, s, a):
        cols = world.colonies
        r = self._card(a.x, a.y, a.w, a.h * 2 // 3, "Colonie (vive per prime)")
        heads = [("", 0), ("nome", 22), ("membri", 290), ("veg/carn", 370), ("picco", 470),
                 ("specialità", 540), ("rapporti", 690), ("storia", a.w - 260)]
        y = r.y
        for name, dx in heads:
            self._t(name, r.x + dx, y, DIM, self.r.small)
        y += 18
        order = sorted(cols.list, key=lambda c: (c.alive == 0, -c.alive))
        for c in order:
            if y > r.bottom - 18:
                break
            color = self.r._color(c.hue, 1.0 if c.alive else 0.2)
            pygame.draw.rect(self.r.screen, color, (r.x, y + 2, 14, 12))
            dim = TXT if c.alive else DIM
            self._t(c.name[:28] + (" †" if not c.alive else ""), r.x + 22, y, dim)
            self._t(c.alive, r.x + 290, y, dim)
            self._t(f"{c.veg}/{c.carn}", r.x + 370, y, dim)
            self._t(c.peak, r.x + 470, y, dim)
            self._t(c.label, r.x + 540, y, dim)
            rel = []
            for o in cols.list:
                if o.id != c.id and o.alive and c.alive:
                    rr = cols.relation(c.id, o.id)
                    if rr == 1:
                        rel.append(f"+{o.name[:6]}")
                    elif rr == 2:
                        rel.append(f"×{o.name[:6]}")
            self._t(" ".join(rel)[:40] or "-", r.x + 690, y, dim, self.r.small)
            hist = c.history[-120:]
            if len(hist) > 1:
                top = max(1, max(hist))
                hx = r.x + a.w - 260
                pts = [(hx + i * 200 / (len(hist) - 1), y + 14 - v / top * 12) for i, v in enumerate(hist)]
                pygame.draw.lines(self.r.screen, color, False, pts, 1)
            y += 19
        self._t("+ = alleata   × = in guerra   (le altre sono rivali)", r.x, r.bottom - 12, DIM, self.r.small)
        r2 = self._card(a.x, a.y + a.h * 2 // 3 + 10, a.w, a.h // 3 - 10, "Fatti tra colonie")
        y = r2.y
        for t, text in cols.log[::-1]:
            if y > r2.bottom - 14:
                break
            y = self._t(f"tick {t:>6}  {text}", r2.x, y, TXT, self.r.small)
        self._t(f"incroci {cols.conjugations}   ibridi {cols.hybrids}   alleanze fatte {cols.alliances_made}"
                f"   guerre {cols.wars}   uccisi dalle batteriocine {cols.bacteriocin_kills}",
                r2.x + 420, r2.y - 20, ACCENT, self.r.small)

    def _bars(self, rect, items, color_fn=None):
        if not items:
            return
        top = max(1e-9, max(v for _, v in items))
        bh = min(22, max(10, rect.h // max(1, len(items)) - 4))
        y = rect.y
        for i, (name, v) in enumerate(items):
            col = color_fn(i, name) if color_fn else SERIES[i % len(SERIES)]
            self._t(name, rect.x, y, TXT, self.r.small)
            w = int((rect.w - 220) * v / top)
            pygame.draw.rect(self.r.screen, col, (rect.x + 150, y + 2, max(1, w), bh - 4))
            self._t(f"{v:.0f}" if top > 5 else f"{v:.2f}", rect.x + 156 + w, y, DIM, self.r.small)
            y += bh

    def _ecology(self, world, s, a):
        half = (a.w - 10) // 2
        r1 = self._card(a.x, a.y, half, a.h // 2 - 5, "Cause di morte")
        deaths = sorted(world.deaths.items(), key=lambda kv: -kv[1])
        self._bars(r1, deaths[:14])
        r2 = self._card(a.x + half + 10, a.y, half, a.h // 2 - 5, "Cibo")
        y = r2.y
        for k, name in enumerate(C.FOOD_KINDS):
            col = C.FOOD_KIND_COLOR[k]
            pygame.draw.rect(self.r.screen, col, (r2.x, y + 3, 12, 12))
            y = self._t(f"  {name:<9} oasi {s['oasi_tipo'][k]:>3}   energia ×{C.FOOD_KIND_ENERGY[k]}"
                        f"   gusto medio {s['gusto'][k]:.2f}", r2.x + 6, y, TXT)
        y += 6
        y = self._t(f"enzimi medi: proteasi {s.get('protease', 0):.2f}   lipasi {s.get('lipase', 0):.2f}", r2.x, y)
        y = self._t(f"cibo totale {s['cibo']:.0f}   oasi seccate {world.oases_dried}", r2.x, y)
        y = self._t(f"orti {s['orti']}   muri costruiti {s['muri_costruiti']}", r2.x, y)
        r3 = self._card(a.x, a.y + a.h // 2 + 5, half, a.h // 2 - 5, "Predatori esterni (protozoi)")
        y = r3.y
        for line in (f"protozoi vivi {s['protozoi']}   arrivati dall'esterno {s['protozoi_arrivati']}",
                     f"batteri mangiati dai protozoi {s['mangiati_protozoi']}",
                     f"protozoi uccisi dai cacciatori {s['protozoi_uccisi']}",
                     f"cacciatori di protozoi {s['cacciatori']}   gene medio {s.get('hunter', 0):.2f}"):
            y = self._t(line, r3.x, y)
        self._chart(pygame.Rect(r3.x, y + 6, r3.w, r3.bottom - y - 8), list(world.history_full),
                    ["protozoi", "cacciatori"], ["protozoi", "cacciatori"], [SERIES[4], SERIES[2]])
        r4 = self._card(a.x + half + 10, a.y + a.h // 2 + 5, half, a.h // 2 - 5, "Fiumi e ambiente")
        y = r4.y
        for line in (f"fiumi {len(world.river_lines)}   batteri in acqua {s['in_acqua']}",
                     f"annegati {s['annegati']}   attraversamenti riusciti {s['attraversamenti']}",
                     f"nuotatori (gene ≥ {C.SWIM_SAFE}) {s['nuotatori']}   gene medio {s.get('swim', 0):.2f}",
                     f"biofilm {s['biofilm']}   spore {s['spore']}   letargo {s['letargo']}",
                     f"infetti da fagi {s['infetti']}   geni scambiati {s['geni_scambiati']}",
                     f"evento in corso: {world.event['nome'] if world.event else 'nessuno'}"):
            y = self._t(line, r4.x, y)
        self._chart(pygame.Rect(r4.x, y + 6, r4.w, r4.bottom - y - 8), list(world.history_full),
                    ["nuotatori", "annegati"], ["nuotatori", "annegati"], [SERIES[0], SERIES[1]])

    def _evolution(self, world, s, a):
        r = self._card(a.x, a.y, a.w, a.h, "Geni: valore medio (barra = posizione nell'intervallo del gene)")
        names = [g for g in C.GENES if g != "hue"]
        colw = (r.w - 20) // 2
        per = (len(names) + 1) // 2
        rows = list(world.history_full)[-200:]
        lh = min(30, (r.h - 10) // per)
        for i, g in enumerate(names):
            x = r.x + (i // per) * (colw + 20)
            y = r.y + (i % per) * lh
            lo, hi, mean = C.GENES[g]
            v = s.get(g, mean)
            f = (v - lo) / (hi - lo)
            self._t(g, x, y, TXT, self.r.small)
            pygame.draw.rect(self.r.screen, (40, 46, 66), (x + 120, y + 3, 200, 9))
            pygame.draw.rect(self.r.screen, SERIES[i % len(SERIES)], (x + 120, y + 3, int(200 * f), 9))
            mx = x + 120 + int(200 * (mean - lo) / (hi - lo))
            pygame.draw.line(self.r.screen, (255, 255, 255), (mx, y + 1), (mx, y + 13))
            self._t(f"{v:.2f}", x + 326, y, DIM, self.r.small)
            hist = [row.get("gene_" + g) for row in rows if row.get("gene_" + g) is not None]
            if len(hist) > 1:
                hx, hw = x + 370, colw - 380
                pts = [(hx + j * hw / (len(hist) - 1), y + 12 - (h_ - lo) / (hi - lo) * 11)
                       for j, h_ in enumerate(hist)]
                pygame.draw.lines(self.r.screen, SERIES[i % len(SERIES)], False, pts, 1)
        self._t("la lineetta bianca è il valore iniziale; a destra la storia del gene", r.x, r.bottom - 10, DIM,
                self.r.small)

    def _biology(self, world, s, a):
        from biology import MIGLIORIE
        side = 360
        r = self._card(a.x, a.y, a.w - side - 10, a.h, f"Biologia reale: {len(MIGLIORIE)} regole prese dai batteri veri")
        groups = []
        for grp, title, _ in MIGLIORIE:
            if not groups or groups[-1][0] != grp:
                groups.append((grp, []))
            groups[-1][1].append(title)
        lh = self.r.small.get_linesize()
        # righe: titolo del gruppo + voci numerate, divise in colonne alte quanto la scheda
        lines, num = [], 1
        for grp, titles in groups:
            if lines:
                lines.append(("", DIM))
            lines.append((grp, ACCENT))
            for t in titles:
                lines.append((f"{num:3d}. {t}", TXT))
                num += 1
        per = max(1, (r.h - lh) // lh)
        ncol = max(3, -(-len(lines) // per))
        colw = r.w // ncol
        maxch = max(8, colw // max(1, self.r.small.size("m")[0]) - 1)
        for n, (txt, colr) in enumerate(lines):
            x = r.x + (n // per) * colw
            y = r.y + (n % per) * lh
            if txt:
                self._t(txt if len(txt) <= maxch else txt[:maxch - 1] + "…", x, y, colr, self.r.small)
        r2 = self._card(a.right - side, a.y, side, a.h, "Adesso nella colonia")
        y = r2.y
        nat = world.natura
        rec = nat.records
        recs = "  ".join(f"{k} {v[0]} (#{v[1]})" for k, v in rec.items())
        for line in (f"{s['stagione']}  luce {s['luce'] * 100:.0f}%",
                     f"Bdellovibrio {s['bdellovibrio']}  bdelloplasti {s['bdelloplasti']}",
                     f"profagi {s['lisogeni']}  Gram+ {s['gram_pos']}  capsule {s['capsulati']}",
                     f"fase stazionaria {s['fase_stazionaria']}  azoto {s['azoto']:.2f}",
                     f"diversità (Shannon) {s['diversita']:.2f}",
                     f"colpi di siringa {nat.counts.get('colpi di siringa', 0)}"
                     f"  DNA dai morti {nat.counts.get('trasformazioni', 0)}",
                     f"spore nel vento {nat.counts.get('spore nel vento', 0)}"
                     f"  cannibalismo SKF {nat.counts.get('cannibalismo prima della spora', 0)}",
                     recs[:44],
                     "rete alimentare (chi ha mangiato chi):",
                     f" carnivori→batteri {world.deaths.get('predato', 0)}"
                     f"  cannibali→carnivori {world.cannibalized}",
                     f" protozoi→batteri {world.protozoa.bacteria_eaten}"
                     f"  cacciatori→protozoi {world.protozoa.killed_by_hunters}",
                     f" Bdellovibrio→batteri {nat.counts.get('uccisi dal Bdellovibrio', 0)}",
                     f"ossigeno medio {s['ossigeno']:.2f}",
                     f"acetato totale {s['acetato']:.0f}",
                     f"respirano {s['aerobi']}  fermentano {s['popolazione'] - s['aerobi']}",
                     f"fotosintetici {s['fotosintetici']}",
                     f"persistenti {s['persistenti']}",
                     f"filamenti (SOS) {s['filamenti']}",
                     f"sciamatori {s['sciamatori']}",
                     f"shock termico {s['shock_termico']}",
                     f"memoria CRISPR {s['con_crispr']}",
                     f"geni portati dai fagi {s['trasduzioni']}",
                     f"figlie non vitali {s['non_vitali']}",
                     f"riserva media {s['riserva_media']:.1f}",
                     f"mutatore medio {s.get('mutator', 0):.2f}",
                     f"pigmento medio {s.get('pigment', 0):.2f}",
                     f"siderofori medi {s.get('siderophore', 0):.2f}",
                     f"magnetosomi medi {s.get('magneto', 0):.2f}"):
            y = self._t(line, r2.x, y)
        self._chart(pygame.Rect(r2.x, y + 8, r2.w, r2.bottom - y - 10), list(world.history_full),
                    ["aerobi", "fotosintetici", "persistenti"], ["aerobi", "foto", "pers"],
                    [SERIES[0], SERIES[2], SERIES[4]])

    def _params(self, world, s, a):
        r = self._card(a.x, a.y, a.w, a.h, "Parametri in tempo reale: trascina i cursori (valgono subito)")
        self._sliders = []
        colw = (r.w - 30) // 2
        per = (len(PARAMS) + 1) // 2
        lh = min(40, (r.h - 60) // per)
        for i, (name, lo, hi, desc) in enumerate(PARAMS):
            x = r.x + (i // per) * (colw + 30)
            y = r.y + (i % per) * lh
            v = getattr(C, name)
            changed = v != self.defaults[name]
            self._t(desc, x, y, ACCENT if changed else TXT, self.r.small)
            self._t(name, x, y + 13, DIM, self.r.small)
            sl = pygame.Rect(x + 250, y + 10, colw - 340, 6)
            pygame.draw.rect(self.r.screen, (40, 46, 66), sl, border_radius=3)
            f = (v - lo) / (hi - lo) if hi > lo else 0
            f = min(1.0, max(0.0, f))
            d = self.defaults[name]
            fd = min(1.0, max(0.0, (d - lo) / (hi - lo)))
            pygame.draw.line(self.r.screen, DIM, (sl.x + int(sl.w * fd), sl.y - 4), (sl.x + int(sl.w * fd), sl.bottom + 4))
            pygame.draw.rect(self.r.screen, (90, 140, 220), (sl.x, sl.y, int(sl.w * f), sl.h), border_radius=3)
            pygame.draw.circle(self.r.screen, ACCENT if changed else (230, 235, 245), (sl.x + int(sl.w * f), sl.centery), 7)
            self._t(f"{v:.4g}", sl.right + 14, y + 4, ACCENT if changed else TXT)
            self._sliders.append((sl, i))
        self._reset_rect = pygame.Rect(r.x, r.bottom - 22, 230, 22)
        pygame.draw.rect(self.r.screen, (60, 70, 110), self._reset_rect, border_radius=5)
        self._t("Ripristina valori iniziali", r.x + 12, r.bottom - 19)
        if self.changes:
            txt = "ultimi cambi: " + "  ·  ".join(f"t{t} {n}={v}" for t, n, v in self.changes[-4:])
            self._t(txt[:150], r.x + 250, r.bottom - 18, DIM, self.r.small)
