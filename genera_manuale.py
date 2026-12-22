"""Genera manuale.html a partire dal codice.

I valori numerici (parametri, geni, sensi del cervello) vengono letti
direttamente da config.py e genome.py, quindi il manuale è sempre allineato
alle regole in uso. Il testo descrittivo è in questo file: quando cambiamo il
comportamento dei batteri, aggiorniamo anche il testo qui e la cronologia.

Uso:  python genera_manuale.py
"""
import datetime
import html
import re
from pathlib import Path

import config as C
import biology
import natura
import dashboard
import genome

ROOT = Path(__file__).parent

def cpp_params(prefix):
    """Le regole nate solo nella versione C++ (nome, valore, spiegazione), lette da cpp/parametri.txt."""
    rows = []
    for line in (ROOT / "cpp" / "parametri.txt").read_text(encoding="utf-8").splitlines():
        found = re.match(r"(\w+)\s*=\s*([^#]*)#\s*(.*)", line)
        if found and found[1].startswith(prefix) and not hasattr(C, found[1]):
            rows.append((found[1], found[2].strip(), found[3]))
    return rows


def cpp_table(*prefixes):
    """Tabella dei parametri C++ che cominciano con uno dei prefissi."""
    rows = [r for p in prefixes for r in cpp_params(p)]
    return ("<table><tr><th>Parametro</th><th>Valore</th><th>Significato</th></tr>"
            + "".join(f"<tr><td><code>{n}</code></td><td class=num>{v}</td><td>{e(d)}</td></tr>" for n, v, d in rows)
            + "</table>")


# Cronologia delle modifiche alle regole (più recente in alto)
CRONOLOGIA = [
    ("2026-12-22", "Vita multicellulare (solo C++): cellule che restano unite dopo la divisione, con soma, germe e gemme."),
    ("2026-12-22", "Colonie enormi (solo C++): fino a 10.000 batteri, con il lavoro diviso tra i core del computer."),
    ("2026-12-22", "Simbiosi (solo C++): vitamine e amminoacidi scambiati tra specie, che finiscono per dipendere l'una dall'altra."),
    ("2026-12-22", "Macchina del tempo (solo C++, tasto F3): si torna indietro, si cambia un parametro e si confrontano "
                   "i due futuri."),
    ("2026-12-22", "Missioni (solo C++, tasto F2): sei partite con un obiettivo, un tempo e un numero limitato di interventi."),
    ("2026-12-22", "Acqua che si muove (solo C++): correnti e vortici trascinano batteri, cibo e sostanze; chi nuota lascia "
                   "una scia che aiuta chi lo segue."),
    ("2026-12-22", "Grafica da microscopio (solo C++, tasto Y): campo chiaro, contrasto di fase e fluorescenza dei geni "
                   "(tasto 8 cambia il gene)."),
    ("2026-12-22", "Corpi morbidi (solo C++): negli urti i batteri si ammaccano e tornano in forma; prima di dividersi si "
                   "allungano e si strozzano in due."),
    ("2026-12-22", "Forma del corpo ereditaria (solo C++): sfere, bastoncini corti e lunghi, spirali e numero di flagelli, "
                   "ognuna con vantaggi e costi."),
    ("2026-12-22", "Terreno vario (solo C++): fango, gel, rocce e cunicoli dove i piccoli si nascondono."),
    ("2026-12-22", "Forme dei cibi (solo C++): zuccheri a quadrifoglio, proteine ovali, grassi esagonali."),
    ("2026-12-22", "Onnivori (solo C++): una specie nuova che caccia prede e, quando non ne trova, mangia anche il cibo "
                   "vegetale, che le rende un decimo. Arriva da fuori in gruppo; arancione con il bordo verde."),
    ("2026-12-22", "Cibo elastico (solo nella versione C++): chi passa sposta i granuli di cibo, l'urto si propaga a quelli "
                   "intorno, poi i granuli rimbalzano e tornano quasi al loro posto, se nessuno li ha mangiati. Da oggi "
                   "si lavora solo sulla versione C++: quella Python resta ferma a prima di questa regola."),
    ("2026-12-22", "Versione C++ con SDL2 nella cartella cpp/: stesse regole, stesso disegno e stessi comandi, circa 20 "
                   "volte più veloce. Le regole si cambiano in cpp/parametri.txt senza ricompilare. Le regole non sono "
                   "cambiate e la versione Python resta."),
    ("2026-12-22", "Terzo blocco: l'elenco delle migliorie arriva a 200 (zolfo e chemiolitotrofi, riciclo di azoto e ferro, "
                   "uccidi il vincitore, spegnitori di quorum, beta-lattamasi, notti fredde, vento di stagione, rete "
                   "alimentare...). Le migliorie sono raggruppate per argomento."),
    ("2026-12-22", f"Natura: altre {len(natura.MIGLIORIE_NATURA)} migliorie (Bdellovibrio, fagi temperati, siringa T6SS, parete "
                   "di Gram e capsula, azoto e azotofissatori, umidità, sale, sorgente calda, acclimatazione, fase "
                   "stazionaria, corpi fruttiferi, vento sulle spore, protozoi che evolvono, notizie in diretta, "
                   "record, indice di diversità, foto con F12)."),
    ("2026-12-22", f"Biologia reale: {len(biology.MIGLIORIE)} regole numerate prese dai batteri veri (ossigeno, luce, "
                   "stagioni, fase di latenza, persistenti, filamenti, sciamatura, siderofori, CRISPR, trasduzione, "
                   "fermentazione, diauxia, ...). Sesta scheda della dashboard, nuove mappe ed eventi; i nuotatori "
                   "esplorano i fiumi per colonizzare l'altra riva; cacciatori di protozoi più velenosi."),
    ("2026-12-22", "Dashboard (tasto TAB) con 5 schede e parametri modificabili in tempo reale."),
    ("2026-12-22", "Predatori esterni: protozoi (amebe) che arrivano dall'esterno e inghiottono i batteri; batteri "
                   "cacciatori di protozoi (gene cacciatore) che li avvelenano e li uccidono da dentro."),
    ("2026-12-22", "Fiumi che attraversano il campo e separano le colonie: corrente, annegamento, gene del nuoto e "
                   "abilità di nuoto imparata attraversando (passa alle figlie)."),
    ("2026-12-22", "Colonie concorrenti (5 all'inizio) con nome, colore e specialità; batteriocine, rancore e guerre; "
                   "alleanze contro la colonia più forte; incroci tra colonie che creano ibridi, colonie e specie nuove."),
    ("2026-12-22", "Tre tipi di cibo (zuccheri, proteine, grassi) con energie diverse, geni degli enzimi (proteasi, "
                   "lipasi) e preferenze imparate: i batteri imparano qual è il cibo migliore per loro e lo cercano."),
    ("2026-12-21", "I carnivori mangiano i vegetariani anche in letargo, spore comprese (prima le spore erano "
                   "\"troppo dure\": i carnivori le inseguivano senza poterle mangiare)."),
    ("2026-12-21", "Risveglio per il cibo: un batterio in letargo che vede del cibo vicino (sotto di sé o entro la "
                   "sua vista) si riprende subito con un po' di energia e va a mangiare."),
    ("2026-12-21", "Carnivori più forti: velocità all'85% (prima 75%, restano più lenti dei vegetariani), balzo "
                   "sulla preda (cattura a 1.3 volte la distanza di contatto), prede fino a 1.4 volte il loro raggio "
                   "(prima 1.2), 90% dell'energia della preda (prima 80%), digestione di 40 tick (prima 60)."),
    ("2026-12-21", "Finestra di gioco ridimensionata e centrata (Chicco poi ha scelto il 95% della larghezza e "
                   "l'80% dell'altezza dello schermo)."),
    ("2026-12-21", "Altre 10 idee di intelligenza: cervello ricorrente con 2 celle di memoria, attenzione sui raggi "
                   "degli occhi, modello degli altri (si mira dove l'altro sta andando), cultura (il sapere imparato "
                   "passa a figlie e giovani senza i geni), specializzazione nel biofilm (raccoglitori, riproduttori, "
                   "difensori), costruzione di muri e orti, scambio di informazioni e alleanze, evoluzione dei sensi "
                   "(occhi, udito, olfatto), gioco dei giovani, indice di intelligenza (QI) nel pannello."),
    ("2026-12-21", "AI avanzata (10 idee): occhi veri a 8 raggi, linguaggio che evolve (uscita voce), previsione "
                   "del futuro con sorpresa e curiosità intrinseca, pianificazione del viaggio verso l'oasi, ormoni "
                   "ed emozioni (fame, paura, sazietà), sonno che consolida i ricordi, fiducia e reputazione negli "
                   "allarmi, falchi e colombe per il cibo conteso, finta morte e trappole vicino alle pozze, "
                   "allevamento con il mouse (6/7) e arena dei campioni (O/P)."),
    ("2026-12-21", "Strumenti: salvataggio e caricamento (K/L), grafici storici (H), cervello del selezionato (B), "
                   "eventi ambientali (V o a caso), pennelli da dio (1-5), regioni isolate (X), modalità veloce "
                   "(M e --veloce), esportazione CSV (J), segui un batterio con diario (I), suoni (U), "
                   "elenco comandi (F1 o ?)."),
    ("2026-12-21", "Intelligenza (10 idee): memoria a breve termine, mappa mentale di cibo e acqua, apprendimento "
                   "durante la vita, cervello che evolve la forma (neuroni e connessioni), imitazione dei vicini in "
                   "forma, ruoli nel branco (inseguitori e aggiratori), vedette, mimetismo e falsi allarmi, "
                   "cooperazione tra parenti, curiosità ed esplorazione."),
    ("2026-12-21", "Ambiente realistico (10 idee): chemiotassi sui nutrienti che si diffondono, quorum sensing e "
                   "biofilm, spore, trasferimento genico orizzontale, tossine e resistenza, temperatura e pH con geni "
                   "di tolleranza, rifiuti metabolici, batteriofagi, albero genealogico con riconoscimento delle "
                   "specie. Tasto T per le mappe dell'ambiente, G per l'albero delle specie. Correzioni: si beve "
                   "anche dalla riva e fino a riserva piena; una parte dei posti è riservata ai carnivori."),
    ("2026-12-21", f"Riposo corretto: prima un vegetariano fermo consumava più di quanto recuperava e non si ricaricava "
                   f"mai (bug). Ora da fermo non consuma e recupera il {C.VEG_REST_GAIN*100:g}% dell'energia massima per "
                   f"tick; sotto il {C.EXHAUSTED*100:g}% si ferma da solo. Letargo: un vegetariano senza energia non "
                   f"muore, resta immobile {C.DORMANCY_TICKS} tick e poi si risveglia ricaricato."),
    ("2026-12-21", f"Oasi dimezzate ({C.OASIS_COUNT}) e raggruppate in {C.OASIS_CLUSTERS} zone; vista dei vegetariani "
                   f"{C.VEG_VIEW} px e dei carnivori {C.CARN_VIEW} px; l'allarme dei vegetariani passa tra compagni entro "
                   f"{C.ALARM_RADIUS} px, il doppio del richiamo dei carnivori ({C.COMM_RADIUS} px). Acqua: pozze vicino "
                   "alle oasi, riserva d'acqua, sete e morte per disidratazione."),
    ("2026-12-21", "Intelligenza delle specie: i vegetariani che vedono un carnivoro danno l'allarme, che passa di "
                   "compagno in compagno e li fa fuggire dalla parte opposta; il richiamo dei carnivori sulla preda "
                   f"viene ripetuto fino a {C.CALL_HOPS} volte e raduna tutto il branco."),
    ("2026-12-21", "Cannibali: quando i carnivori sono in difficoltà (poche prede intorno) alcune figlie mutano in "
                   "cannibali, che mangiano anche gli altri carnivori ma danno sempre la priorità alle prede "
                   "vegetariane. I carnivori sentono l'odore dei cannibali come pericolo."),
    ("2026-12-21", "Cadaveri: restano sul campo per CORPSE_TICKS tick con la loro energia e sono cibo per i "
                   "carnivori; poi si decompongono in nutrienti. Nuovo gene dieta: i carnivori si specializzano in "
                   "predatori (rosso vivo) o saprofagi (rosso scuro). Dopo un urto il batterio sceglie la direzione "
                   "più libera invece di una casuale, così il traffico defluisce."),
    ("2026-12-21", "I carnivori non mangiano più i nutrienti delle oasi: vivono solo di prede (scelta di Chicco "
                   "per evitare che dominassero la colonia)."),
    ("2026-12-21", "Carnivori: vita 5 volte più lunga e metabolismo più basso del 90% (10% di un vegetariano). "
                   "Coda dei batteri lunga 2 pixel. Due occhi animati per ogni batterio: guardano dove il batterio "
                   "sta per girare (i carnivori fissano la preda) e ogni tanto sbattono le palpebre."),
    ("2026-12-21", "Zoom avanti/indietro (rotellina centrata sul mouse, tasti E/Q) con disegno contestuale: da "
                   "vicino forma, flagello e nucleoide, da lontano solo punti colorati. Urti veri: i batteri non si "
                   "sovrappongono più e dopo un urto girano in una direzione casuale. ESC per uscire (Q ora è zoom)."),
    ("2026-12-21", "Oasi e deserti: il cibo esiste solo in oasi sparse. Il cibo mangiato non ricresce sul posto ma "
                   "nell'oasi con meno batteri; le oasi svuotate si seccano e ne nasce una nuova in un'area "
                   "diversa. I batteri nel deserto seguono il profumo delle oasi. Tolte la ricrescita logistica "
                   "e la diffusione del cibo."),
    ("2026-12-21", f"Campo di gioco virtuale di {C.WORLD_W}×{C.WORLD_H} pixel con vista scorrevole "
                   "(A/D/W/Z, MAIUSC per andare veloci, C per centrare sul batterio selezionato) e minimappa in "
                   "basso a destra: un click o un trascinamento sulla minimappa sposta la vista. I cervelli di "
                   "tutti i batteri vengono calcolati insieme per andare più veloci."),
    ("2026-12-21", "Più intelligenza nel movimento: il consumo dipende dalla velocità (costo ∝ velocità²), "
                   "nuova uscita del cervello \"scatto\" per fuggire più veloci, i batteri rallentano con poca "
                   "energia e si fermano; da fermi il metabolismo cala e recuperano energia. Istinto di fuga dai "
                   "carnivori. I carnivori, più lenti, hanno un metabolismo più lento (70%)."),
    ("2026-12-21", "I carnivori vivono 3 volte più a lungo dei vegetariani. La ricrescita del cibo è "
                   "dimezzata (e anche il seme spontaneo), quindi la colonia è più piccola e la carestia più frequente."),
    ("2026-12-21", "Carnivori: mutazione che trasforma un vegetariano in carnivoro, molto più probabile "
                   "in carestia. I carnivori sono rossi, più lenti, si scambiano via radio la posizione delle "
                   "prede, cacciano in branco prede più grandi e dividono il pasto. Nuovi sensi di pericolo per "
                   "tutti. Frecce SU/GIÙ per la velocità di movimento. Cibo visibile come granuli verdi. "
                   "Pannello con vegetariani e carnivori."),
    ("2026-12-21", "Prima versione: cibo con ricrescita e diffusione, cervello neurale a 8 sensi, "
                   "metabolismo, crescita, scissione binaria con mutazioni, morte per fame o vecchiaia, "
                   "riciclo dei corpi."),
]

GENI_DESCR = {
    "sulfur": ("Zolfo (chemiolitotrofo)", "Ricava energia dallo zolfo della sorgente calda, senza cibo. Costa anche dove lo zolfo non c'è."),
    "quench": ("Spegnitore di quorum", "Distrugge i segnali di quorum delle altre colonie: dove ce ne sono tanti, gli altri non formano biofilm. Costa."),
    "gram": ("Parete di Gram", "0 = Gram-negativo (membrana esterna: resiste agli antibiotici), 1 = Gram-positivo (parete spessa: perde meno acqua, immune al Bdellovibrio, meno colpito dalle batteriocine). La parete spessa costa."),
    "capsule": ("Capsula", "Strato viscido attorno alla cellula: protegge da protozoi, fagi, secchezza e Bdellovibrio, ma rallenta e costa."),
    "t6ss": ("Siringa T6SS", "A contatto con un batterio di una colonia nemica (non alleata) gli inietta una tossina. Costa tenerla carica."),
    "nfix": ("Azotofissatore", "Cattura l'azoto dall'aria e lo rilascia nel terreno; funziona solo con poco ossigeno o nel biofilm. Costa."),
    "osmo": ("Osmoprotettori", "Soluti compatibili che proteggono dal sale (salina, rive salmastre d'estate). Costano."),
    "aerobic": ("Aerobico", "Quanto usa l'ossigeno: alto = resa migliore dove c'è ossigeno, ma soffre dove manca; basso = fermenta (resa minore, produce acetato)."),
    "photo": ("Fotosintesi", "Ricava un po' di energia dalla luce di giorno; costa mantenere i pigmenti."),
    "siderophore": ("Sideroforo", "Produce molecole che catturano il ferro; il ferro raccolto aiuta a crescere anche i vicini (che possono approfittarne)."),
    "mutator": ("Mutatore", "Ripara male il DNA: muta di più (utile quando l'ambiente cambia, dannoso quando è stabile)."),
    "pigment": ("Pigmento", "Protegge dai raggi UV di mezzogiorno; costa un poco."),
    "magneto": ("Magnetosomi", "Piccole calamite interne: il batterio tiene meglio la direzione (meno vagabondaggio casuale)."),
    "max_speed": ("Velocità massima", "Quanto veloce può nuotare. Più alta = raggiunge prima il cibo, ma costa energia a ogni tick."),
    "sense_radius": ("Raggio di percezione", "A che distanza il batterio \"annusa\" il cibo davanti, a sinistra e a destra. Costa energia proporzionalmente."),
    "efficiency": ("Efficienza", "Quanta energia ricava da un'unità di nutriente. Più alta = più energia, ma ha un costo fisso di mantenimento."),
    "division_size": ("Taglia di divisione", "Raggio a cui il batterio si divide. Piccola = si riproduce spesso con figlie fragili; grande = meno figlie ma più robuste."),
    "max_age": ("Età massima", f"Numero di tick dopo i quali il batterio muore di vecchiaia. I carnivori vivono {C.CARNIVORE_LIFESPAN_FACTOR:g} volte tanto."),
    "diet": ("Dieta", "Solo per i carnivori: 0 = predatore (caccia prede vive), 1 = saprofago (mangia cadaveri). Vedi Cadaveri e saprofagi."),
    "toxin": ("Tossine", "Quante tossine (antibiotici) produce: avvelenano i vicini, ma il produttore è immune alle proprie. Costa energia."),
    "resistance": ("Resistenza", "Quanto resiste alle tossine degli altri. Costa energia."),
    "phage_res": ("Antifago", "Resistenza ai batteriofagi (come il sistema CRISPR dei batteri veri). Costa energia."),
    "temp_opt": ("Temperatura preferita", "0 = ama il freddo, 1 = ama il caldo. Lontano dalla sua temperatura il batterio consuma di più."),
    "ph_opt": ("pH preferito", "0 = ama l'acido, 1 = ama il basico. Lontano dal suo pH il batterio consuma di più."),
    "sporulation": ("Sporulazione", "Probabilità di diventare spora quando va in letargo in una zona senza cibo."),
    "curiosity": ("Curiosità", "Voglia di esplorare: con cibo scarso ed energia sufficiente parte in una direzione nuova."),
    "sentinel": ("Vedetta", "Solo vegetariani: sopra 0.5 il batterio fa la vedetta (vede più lontano, sta ai bordi, mangia meno)."),
    "flank": ("Aggiramento", "Solo carnivori: sopra 0.5 il carnivoro taglia la strada alla preda invece di inseguirla."),
    "camo": ("Mimetismo", "Più è alto, più da vicino un carnivoro deve arrivare per vederlo. Costa energia."),
    "deceit": ("Inganno", "Solo vegetariani: tendenza a lanciare falsi allarmi per restare soli sul cibo."),
    "aggression": ("Aggressività", "Solo vegetariani: sopra 0.5 è un FALCO che lotta per il cibo conteso, sotto una COLOMBA che cede."),
    "thanatosis": ("Finta morte", "Solo vegetariani: tendenza a fingersi morto quando un carnivoro è addosso."),
    "ambush": ("Agguato", "Solo carnivori: sopra 0.5 tende trappole, aspettando le prede vicino alla pozza dove ha già cacciato."),
    "foresight": ("Previdenza", "Modello degli altri: quanto anticipa dove andranno la preda (carnivori) o il carnivoro (vegetariani)."),
    "caste": ("Casta", "Nel biofilm: vicino a 0 preferisce raccogliere cibo, vicino a 0.5 riprodursi, vicino a 1 difendere."),
    "builder": ("Costruttore", "Sopra 0.5 costruisce muri di matrice contro i carnivori e semina orti vicino alle oasi."),
    "eyesight": ("Vista", "Portata degli occhi (0.5 = normale). Sotto 0.1 il batterio è cieco ma risparmia energia."),
    "hearing": ("Udito", "Portata a cui sente le voci (0.5 = normale). Sotto 0.1 è sordo."),
    "smell": ("Olfatto fine", "Forza della chemiotassi (0.5 = normale). Sotto 0.1 sente solo il profumo lontano delle oasi."),
    "protease": ("Proteasi", "Enzima per digerire le proteine (oasi arancioni). Costa energia a ogni tick."),
    "lipase": ("Lipasi", "Enzima per digerire i grassi (oasi gialle), il cibo più ricco. Costa energia a ogni tick."),
    "bacteriocin": ("Batteriocine", "Veleno di colonia: colpisce solo le colonie rivali (compagni e alleati sono immuni). Costa energia."),
    "pilus": ("Pilo", "Voglia di incrociarsi (coniugazione) con batteri di altre colonie: da qui nascono gli ibridi e le specie nuove."),
    "swim": ("Nuoto", f"Flagelli potenti: sopra {C.SWIM_SAFE} il batterio attraversa i fiumi senza annegare. Si somma a quello che ha imparato attraversando."),
    "hunter": ("Cacciatore di protozoi", f"Sopra {C.HUNTER_MIN} il vegetariano attacca i protozoi e, se inghiottito, spesso li uccide da dentro."),
    "hue": ("Colore", "Solo estetico, solo per i vegetariani: va dal giallo-verde al viola, MAI rosso (riservato ai carnivori). Muta come gli altri geni, così le linee genetiche si riconoscono a colpo d'occhio."),
}

SENSI_DESCR = {
    "cibo_qui": "Vegetariano: nutriente nella cella in cui si trova (0 = vuota, 1 = piena). Carnivoro: quanto la preda è a portata di bocca.",
    "cibo_davanti": "Vegetariano: nutriente davanti, alla distanza di percezione, meno quello qui. Carnivoro: preda (vista o segnalata) davanti.",
    "cibo_sinistra": "Come sopra, 45° a sinistra (carnivoro: preda sulla sinistra).",
    "cibo_destra": "Come sopra, 45° a destra (carnivoro: preda sulla destra).",
    "pericolo_qui": "Odore di pericolo nella zona (0 = nessuno, 1 = molto): per i vegetariani i carnivori, per i carnivori i cannibali.",
    "pericolo_lato": "Odore di pericolo a destra meno a sinistra: serve per imparare a scappare dal lato giusto.",
    "energia": "Energia attuale / 100 (massimo 2).",
    "affollamento": "Numero di vicini entro 30 pixel / 6 (massimo 2).",
    "dimensione": "Raggio attuale / taglia di divisione (1 = pronto a dividersi).",
    "bias": "Costante 1: permette al cervello di avere comportamenti di base.",
    "cibo_trend": "MEMORIA: il cibo qui è aumentato (+) o diminuito (−) rispetto al tick prima. È il modo in cui i batteri veri fanno chemiotassi: confrontano ora con un attimo fa.",
    "memoria_a": "MEMORIA: il valore del neurone nascosto 5 al tick prima (il cervello si ricorda di sé).",
    "memoria_b": "MEMORIA: il valore del neurone nascosto 6 al tick prima.",
    "occhio_davanti": "OCCHI: raggio dritto davanti. Valore = vicinanza (1 = attaccato, 0.33 = al limite della vista, 0 = niente) × tipo: cibo +1, acqua +0.6, compagno +0.3, muro −0.5, nemico −1.",
    "occhio_dx45": "OCCHI: raggio 45° a destra.",
    "occhio_destra": "OCCHI: raggio 90° a destra.",
    "occhio_dx135": "OCCHI: raggio 135° a destra (dietro a destra).",
    "occhio_dietro": "OCCHI: raggio dritto dietro.",
    "occhio_sx135": "OCCHI: raggio 135° a sinistra.",
    "occhio_sinistra": "OCCHI: raggio 90° a sinistra.",
    "occhio_sx45": "OCCHI: raggio 45° a sinistra.",
    "voce_sentita": "LINGUAGGIO: media delle voci dei vicini della stessa dieta (−1..1).",
    "voce_lato": "LINGUAGGIO: da che parte arriva la voce più forte (+ destra, − sinistra).",
    "sorpresa": "PREVISIONE: quanto il mondo è diverso da come il cervello lo aveva previsto.",
    "fame": "ORMONI: fame, che segue lentamente la mancanza di energia.",
    "paura": "ORMONI: paura, sale di colpo con il pericolo e si spegne piano.",
    "sazieta": "ORMONI: sazietà, sale mangiando e cala piano.",
    "cella_a": "CERVELLO RICORRENTE: prima cella di memoria a lungo termine (−1..1).",
    "cella_b": "CERVELLO RICORRENTE: seconda cella di memoria a lungo termine.",
}


def e(x):
    return html.escape(str(x))


def fmt(v):
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def parametri_da_config():
    """Legge config.py e restituisce [(sezione, [(nome, valore, commento)])]."""
    sezioni, corrente = [], None
    testo = (ROOT / "config.py").read_text(encoding="utf-8")
    for riga in testo.splitlines():
        m = re.match(r"#\s*---\s*(.+?)\s*-*$", riga)
        if m:
            corrente = (m.group(1), [])
            sezioni.append(corrente)
            continue
        m = re.match(r"([A-Z_]+)\s*=\s*([^#]+?)\s*(?:#\s*(.*))?$", riga)
        if m and corrente is not None and hasattr(C, m.group(1)):
            corrente[1].append((m.group(1), fmt(getattr(C, m.group(1))), m.group(3) or ""))
    return [s for s in sezioni if s[1]]


def tabella_parametri():
    out = []
    for titolo, righe in parametri_da_config():
        out.append(f"<h3>{e(titolo)}</h3><table><tr><th>Parametro</th><th>Valore</th><th>Significato</th></tr>")
        for nome, val, comm in righe:
            out.append(f"<tr><td><code>{e(nome)}</code></td><td class=num>{e(val)}</td><td>{e(comm)}</td></tr>")
        out.append("</table>")
    return "\n".join(out)


def tabella_geni():
    out = ["<table><tr><th>Gene</th><th>Min</th><th>Max</th><th>Iniziale</th><th>Effetto</th></tr>"]
    for nome, (lo, hi, mean) in C.GENES.items():
        titolo, descr = GENI_DESCR.get(nome, (nome, ""))
        out.append(f"<tr><td><b>{e(titolo)}</b><br><code>{e(nome)}</code></td>"
                   f"<td class=num>{fmt(lo)}</td><td class=num>{fmt(hi)}</td>"
                   f"<td class=num>{fmt(mean)}</td><td>{e(descr)}</td></tr>")
    out.append("</table>")
    return "\n".join(out)


def tabella_sensi():
    out = ["<table><tr><th>#</th><th>Senso</th><th>Cosa misura</th></tr>"]
    for i, nome in enumerate(genome.INPUTS, 1):
        out.append(f"<tr><td class=num>{i}</td><td><code>{e(nome)}</code></td><td>{e(SENSI_DESCR.get(nome, ''))}</td></tr>")
    out.append("</table>")
    return "\n".join(out)


def elenco_migliorie():
    out, gruppo = [], None
    for n, (g, t, d) in enumerate(biology.MIGLIORIE, 1):
        if g != gruppo:
            if gruppo is not None:
                out.append("</ol>")
            out.append(f"<h3>{e(g)}</h3><ol start='{n}'>")
            gruppo = g
        out.append(f"<li><b>{e(t)}</b>: {e(d)}</li>")
    out.append("</ol>")
    return "\n".join(out)


def cronologia():
    return "\n".join(f"<tr><td class=num>{e(d)}</td><td>{e(t)}</td></tr>" for d, t in CRONOLOGIA)


CSS = """
:root{--bg:#0f1118;--panel:#181b25;--line:#2a2f3e;--text:#d9dee8;--dim:#8a91a3;--acc:#ffd98a;--blue:#6ec8ff;--green:#7ed26e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 -apple-system,system-ui,Segoe UI,Roboto,sans-serif}
nav{position:fixed;top:0;left:0;bottom:0;width:230px;background:var(--panel);border-right:1px solid var(--line);padding:24px 18px;overflow:auto}
nav h1{font-size:20px;color:var(--acc);margin:0 0 4px;letter-spacing:.05em}nav .ver{color:var(--dim);font-size:13px;margin-bottom:18px}
nav a{display:block;color:var(--text);text-decoration:none;padding:4px 8px;border-radius:6px;font-size:14px}nav a:hover{background:var(--line)}
main{margin-left:230px;padding:32px 48px 80px;max-width:1050px}
h2{color:var(--acc);border-bottom:1px solid var(--line);padding-bottom:6px;margin-top:48px}h3{color:var(--blue);margin-top:28px}
table{border-collapse:collapse;width:100%;margin:10px 0 18px;font-size:14px}th,td{border:1px solid var(--line);padding:7px 10px;text-align:left;vertical-align:top}
th{background:var(--panel);color:var(--dim);font-weight:600}td.num{font-family:ui-monospace,Menlo,Consolas,monospace;white-space:nowrap}
code{font-family:ui-monospace,Menlo,Consolas,monospace;background:#232838;padding:1px 5px;border-radius:4px;font-size:.9em}
.formula{font-family:ui-monospace,Menlo,Consolas,monospace;background:var(--panel);border-left:3px solid var(--green);padding:10px 14px;margin:10px 0;white-space:pre-wrap}
.box{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:14px 0}
ol.steps li{margin:6px 0}img{max-width:100%;border:1px solid var(--line);border-radius:8px}
kbd{border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:0 6px;background:var(--panel);font-family:ui-monospace,Menlo,monospace;font-size:.9em}
@media(max-width:800px){nav{position:static;width:auto}main{margin:0;padding:20px}}
"""


def genera():
    oggi = datetime.date.today().isoformat()
    pagina = f"""<!DOCTYPE html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BACTERIALS – Manuale</title><style>{CSS}</style></head><body>
<nav><h1>BACTERIALS</h1><div class=ver>Manuale · aggiornato {oggi}</div>
<a href="#panoramica">Panoramica</a><a href="#avvio">Avvio e comandi</a><a href="#cpp">Versione C++</a><a href="#campo">Campo, vista e minimappa</a><a href="#mondo">Oasi e deserti</a>
<a href="#batterio">Il batterio</a><a href="#ciclo">Un tick di vita</a><a href="#energia">Energia e metabolismo</a>
<a href="#acqua">Acqua e sete</a><a href="#scatto">Scatto, riposo e letargo</a><a href="#crescita">Crescita e divisione</a><a href="#morte">Morte</a><a href="#genoma">Il genoma</a>
<a href="#mutazioni">Mutazioni ed evoluzione</a><a href="#carnivori">I carnivori</a><a href="#cadaveri">Cadaveri e saprofagi</a><a href="#cannibali">Cannibali</a><a href="#onnivori">Onnivori</a><a href="#terreno">Terreno vario</a><a href="#forme">Forma del corpo</a><a href="#morbidi">Corpi morbidi</a><a href="#microscopio">Microscopio</a><a href="#correnti">Acqua che si muove</a><a href="#missioni">Missioni</a><a href="#tempo">Macchina del tempo</a><a href="#simbiosi">Simbiosi</a><a href="#enormi">Colonie enormi</a><a href="#multicellulare">Vita multicellulare</a><a href="#allarme">Allarme dei vegetariani</a><a href="#ambiente">Ambiente realistico</a><a href="#specie">Specie e albero genealogico</a><a href="#cervello">Il cervello (AI)</a><a href="#intelligenza">Intelligenza</a><a href="#ai">AI avanzata</a><a href="#gruppo">AI di gruppo</a><a href="#reale">Simulatore realistico</a><a href="#biologia">Biologia reale</a><a href="#interazioni">Interazioni</a>
<a href="#strumenti">Strumenti</a><a href="#pannello">Il pannello</a><a href="#parametri">Tutti i parametri</a><a href="#cronologia">Cronologia</a></nav>
<main>
<h2 id="panoramica">Panoramica</h2>
<p>BACTERIALS simula una colonia di batteri in una piastra di coltura. Ogni batterio è un individuo con un
<b>genoma</b> (tratti fisici) e un <b>cervello neurale</b> che decide come muoversi. Nessun comportamento
"intelligente" è scritto a mano: quando un batterio si divide, le figlie ereditano geni e cervello con
piccole <b>mutazioni casuali</b>, e la selezione naturale (chi mangia meglio si riproduce di più) fa emergere
da sola le strategie più adatte.</p>
<img src="docs/screenshot.png" alt="Schermata della simulazione">

<h2 id="avvio">Avvio e comandi</h2>
<div class=formula>pip install -r requirements.txt
python main.py</div>
<table><tr><th>Comando</th><th>Azione</th></tr>
<tr><td><kbd>SPAZIO</kbd></td><td>Pausa / riprendi</td></tr>
<tr><td><kbd>N</kbd></td><td>Avanza di un solo tick (in pausa)</td></tr>
<tr><td><kbd>+</kbd> / <kbd>-</kbd></td><td>Velocità del tempo (1–20 tick per fotogramma)</td></tr>
<tr><td><kbd>↑</kbd> / <kbd>↓</kbd></td><td>Velocità di movimento di tutti i batteri (da x0.1 a x3.0, passi di 0.1). Attenzione: nuotare più veloce costa più energia</td></tr>
<tr><td><kbd>A</kbd> <kbd>D</kbd> <kbd>W</kbd> <kbd>Z</kbd></td><td>Sposta la vista: A sinistra, D destra, W su, Z giù (tieni premuto; con <kbd>MAIUSC</kbd> 4 volte più veloce)</td></tr>
<tr><td><kbd>C</kbd></td><td>Centra la vista sul batterio selezionato</td></tr>
<tr><td>Rotellina del mouse</td><td>Zoom avanti/indietro sul punto sotto il mouse</td></tr>
<tr><td><kbd>E</kbd> / <kbd>Q</kbd></td><td>Zoom avanti / indietro sul centro della vista</td></tr>
<tr><td>Click sulla minimappa</td><td>Centra la vista sul punto cliccato (tenendo premuto la vista segue il mouse)</td></tr>
<tr><td>Click sinistro</td><td>Su un batterio: lo seleziona e ne mostra i dati. Altrove: aggiunge cibo</td></tr>
<tr><td>Click destro</td><td>Aggiunge un nuovo batterio con genoma iniziale</td></tr>
<tr><td><kbd>F</kbd></td><td>Mostra / nasconde i nutrienti</td></tr>
<tr><td><kbd>S</kbd></td><td>Mostra il raggio di percezione di tutti i batteri</td></tr>
<tr><td><kbd>T</kbd></td><td>Cambia la mappa dell'ambiente sopra il campo: nessuna, temperatura, pH, tossine, rifiuti, fagi, quorum, nutrienti diffusi</td></tr>
<tr><td><kbd>G</kbd></td><td>Mostra / nasconde l'albero genealogico delle specie</td></tr>
<tr><td><kbd>TAB</kbd></td><td><b>Dashboard</b>: panoramica, colonie, ecologia, evoluzione dei geni, biologia e parametri da cambiare in tempo reale</td></tr>
<tr><td><kbd>F12</kbd></td><td>Foto della finestra, salvata in <code>esportazioni/</code></td></tr>
<tr><td><kbd>F1</kbd> o <kbd>?</kbd></td><td>Elenco di tutti i comandi sullo schermo</td></tr>
<tr><td><kbd>K</kbd> / <kbd>L</kbd></td><td>Salva la colonia / carica l'ultimo salvataggio (premendo ancora L, quelli più vecchi)</td></tr>
<tr><td><kbd>H</kbd></td><td>Finestra dei grafici storici</td></tr>
<tr><td><kbd>B</kbd></td><td>Mostra il cervello del batterio selezionato mentre decide</td></tr>
<tr><td><kbd>V</kbd></td><td>Scatena un evento ambientale a caso</td></tr>
<tr><td><kbd>1</kbd>–<kbd>5</kbd>, <kbd>0</kbd></td><td>Pennelli: oasi, muro, acqua, tossine, gomma; 0 = nessun pennello</td></tr>
<tr><td><kbd>6</kbd> / <kbd>7</kbd></td><td>Allevamento: con il click sinistro premi / punisci il batterio cliccato</td></tr>
<tr><td><kbd>O</kbd></td><td>Salva il batterio selezionato come campione (geni e cervello)</td></tr>
<tr><td><kbd>P</kbd></td><td>Arena: i campioni salvati gareggiano; di nuovo P chiude la classifica</td></tr>
<tr><td><kbd>X</kbd></td><td>Divide il campo in 4 regioni isolate (e le riunisce)</td></tr>
<tr><td><kbd>M</kbd></td><td>Modalità veloce: il campo non viene disegnato</td></tr>
<tr><td><kbd>J</kbd></td><td>Esporta statistiche e genomi in CSV</td></tr>
<tr><td><kbd>I</kbd></td><td>Segue il batterio selezionato e mostra il suo diario</td></tr>
<tr><td><kbd>U</kbd></td><td>Suoni accesi / spenti</td></tr>
<tr><td><kbd>Y</kbd></td><td>Microscopio (solo C++): campo chiaro, contrasto di fase, fluorescenza, vista normale</td></tr>
<tr><td><kbd>F2</kbd></td><td>Missioni (solo C++): elenco, poi un click per cominciare</td></tr>
<tr><td><kbd>F3</kbd></td><td>Macchina del tempo (solo C++): ← e → scelgono il momento, INVIO ci torna</td></tr>
<tr><td><kbd>F4</kbd></td><td>Passa all'altro futuro (solo C++)</td></tr>
<tr><td><kbd>8</kbd></td><td>Fluorescenza: cambia il gene che si illumina (solo C++)</td></tr>
<tr><td><kbd>R</kbd></td><td>Ricomincia da capo</td></tr>
<tr><td><kbd>ESC</kbd></td><td>Esci</td></tr></table>

<h2 id="cpp">Versione C++ (più veloce)</h2>
<p>Nella cartella <code>cpp/</code> c'è la stessa simulazione riscritta in C++ con SDL2: stesso disegno e stessi
comandi di questo manuale. <b>È la versione su cui si lavora</b>: le regole nuove, come il
<a href="#elastico" style="color:var(--blue)">cibo elastico</a>, ci sono solo qui. Con la popolazione piena un tick costa circa 8 millesimi di secondo invece di
150–175 (più circa 3 per il cibo elastico): è più di <b>10 volte più veloce</b>.</p>
<div class=formula>cd cpp
./compila.sh
./bacterials</div>
<ul><li>Sul Mac serve <a href="https://brew.sh" style="color:var(--blue)">Homebrew</a>: la prima volta lo script installa da solo quello che manca
(cmake, sdl2, sdl2_ttf).</li>
<li><b>Cambiare le regole:</b> si modifica <code>cpp/parametri.txt</code> e si riavvia, senza ricompilare. I nomi sono gli
stessi della tabella <a href="#parametri" style="color:var(--blue)">Tutti i parametri</a>. Una riga sbagliata viene segnalata e ignorata.</li>
<li><b>Senza finestra:</b> <code>./bacterials --veloce 20000 --seme 3</code>.</li>
<li><b>Salvataggi:</b> questa versione usa file suoi (<code>.bct</code>, campioni <code>.bcc</code>) nella cartella
<code>cpp/{C.SAVE_DIR}/</code>; quelli della versione Python non si possono caricare.</li>
<li><b>Seme:</b> lo stesso numero dà una partita diversa da quella in Python, ma con le stesse regole.</li></ul>
<img src="docs/screenshot_cpp.png" alt="Schermata della versione C++">

<h2 id="campo">Campo, vista e minimappa</h2>
<p>Il campo di gioco è <b>{C.WORLD_W}×{C.WORLD_H}</b> pixel virtuali. Sullo schermo se ne vede una porzione:
la <b>vista</b>, cioè tutta la finestra tranne il pannello a destra. All'avvio la finestra occupa il
{fmt(round(C.WINDOW_W_FRAC*100))}% della larghezza e il {fmt(round(C.WINDOW_H_FRAC*100))}% dell'altezza dello schermo
(su uno schermo 1920×1080 la vista è {int(1920*C.WINDOW_W_FRAC)-C.PANEL_W}×{int(1080*C.WINDOW_H_FRAC)} pixel). Le sue coordinate attuali sono scritte in alto nel pannello.</p>
<ul><li>Sposta la vista con <kbd>A</kbd> (sinistra), <kbd>D</kbd> (destra), <kbd>W</kbd> (su) e <kbd>Z</kbd> (giù):
{C.PAN_SPEED} pixel per fotogramma, ×4 tenendo premuto <kbd>MAIUSC</kbd>.</li>
<li><kbd>C</kbd> centra la vista sul batterio selezionato.</li>
<li><b>Zoom</b>: la rotellina ingrandisce o rimpicciolisce tenendo fermo il punto sotto il mouse; <kbd>E</kbd> e
<kbd>Q</kbd> fanno lo stesso sul centro della vista. Lo zoom va da ×{fmt(C.ZOOM_MIN)} (tutto il campo) a ×{fmt(C.ZOOM_MAX)},
con passi di ×{fmt(C.ZOOM_STEP)}. Il valore è scritto nel pannello e il rettangolo della minimappa si allarga o si stringe.</li>
<li><b>Disegno contestuale</b>: da vicino ogni batterio ha forma a bastoncello, coda, nucleoide e occhi; da più lontano restano solo forma e bordo; da molto lontano diventa un punto colorato (i carnivori un po'
più grandi). Il cibo da vicino è fatto di granuli, da lontano diventa una macchia verde continua.</li>
<li>La <b>minimappa</b> ({C.MINIMAP_W}×{C.MINIMAP_H}, in basso a destra) mostra tutto il campo: il cibo in verde,
le oasi, i vegetariani come punti azzurri, i carnivori come punti rossi e la vista attuale come un rettangolo bianco.
Un click su un punto della minimappa centra lì la vista; tenendo premuto la vista segue il mouse.</li></ul>
<p>La colonia parte al centro del campo, in un'oasi, e si espande migrando da un'oasi all'altra. Per
mantenere la simulazione fluida c'è un tetto di sicurezza di {C.MAX_BACTERIA} batteri (10.000 nella versione C++), oltre il quale nessuno si divide.</p>

<h2 id="mondo">Il terreno: oasi e deserti</h2>
<p>Il campo è diviso in celle di {C.FOOD_CELL}×{C.FOOD_CELL} pixel, ognuna con una densità di nutriente da 0 a
{fmt(C.FOOD_MAX)} (per area di 10×10 pixel). Sulla mappa ogni cella mostra un <b>granulo</b>: più è grande e
luminoso, più nutriente contiene.</p>
<h3>Forme dei cibi (solo versione C++)</h3>
<p>Ogni tipo di cibo ha la sua forma, oltre al colore: <b>zuccheri</b> verdi a quadrifoglio, <b>proteine</b> arancioni
ovali, <b>grassi</b> gialli esagonali. È solo un modo di disegnarli: le regole non cambiano. Per scambiarle si cambia
<code>FOOD_SHAPE</code> in <code>cpp/parametri.txt</code> (0 tondo, 1 quadrifoglio, 2 ovale, 3 esagono). Da molto lontano
si vede solo il colore.</p>
<img src="docs/forme_cibi.png" alt="Le tre forme dei cibi">
<h3 id="elastico">Cibo elastico (solo versione C++)</h3>
<p>I granuli non sono fissi: un batterio (o un protozoo) che passa li <b>sposta di lato</b> per farsi strada. Il granulo
spostato urta quelli vicini, che si spostano a loro volta: la spinta si propaga intorno e si smorza. Passato il
batterio, i granuli <b>rimbalzano</b> avanti e indietro e tornano <b>quasi</b> dov'erano. Un granulo
mangiato non torna. Chi è fermo mangia ma non spinge. Il batterio mangia il granulo che ha davvero più vicino, anche se
è fuori posto; la quantità di cibo non cambia.</p>
<img src="docs/cibo_elastico.gif" alt="Un batterio attraversa un'oasi e sposta il cibo">
<table><tr><th>Parametro</th><th>Valore</th><th>Significato</th></tr>
{"".join(f"<tr><td><code>{n}</code></td><td class=num>{v}</td><td>{e(d)}</td></tr>" for n, v, d in cpp_params("FOOD_") if n != "FOOD_SHAPE")}</table>
<p>Si cambiano in <code>cpp/parametri.txt</code>; spinta, rimbalzo, onda e attrito anche dalla dashboard, mentre la
simulazione corre. Con <code>FOOD_PUSH = 0</code> il cibo torna fermo come prima.</p>
<h3>Oasi e deserti</h3>
<p>Il cibo esiste solo nelle <b>oasi</b>: {C.OASIS_COUNT} zone circolari con raggio da {C.OASIS_RADIUS[0]} a
{C.OASIS_RADIUS[1]} pixel, più ricche al centro e più povere ai bordi. Le oasi non sono sparse a caso: sono
<b>raggruppate</b> in {C.OASIS_CLUSTERS} zone fertili, ognuna un disco di raggio {C.CLUSTER_RADIUS} pixel (la prima al
centro del campo). Tra una zona e l'altra c'è deserto aperto, e anche un'oasi che si secca rinasce dentro la sua zona. Tutto il resto è <b>deserto</b>: lì il cibo
non c'è e non cresce mai. All'inizio le oasi sono piene tra il {fmt(C.OASIS_START_FILL[0]*100)}% e il
{fmt(C.OASIS_START_FILL[1]*100)}%; la colonia nasce in un'oasi piena al centro del campo.</p>
<h3>Il cibo ricresce altrove</h3>
<p>Il cibo mangiato <b>non ricresce dove è stato mangiato</b>. In tutto il campo ricrescono
{fmt(C.FOOD_REGROW_TOTAL)} unità di cibo per tick, e vanno tutte nell'oasi <b>con meno batteri</b> (a parità, la più
vuota). Quindi dove la colonia mangia il cibo finisce, e intanto cresce in un'oasi lontana: i batteri devono
migrare per sopravvivere.</p>
<h3>Le oasi si seccano e rinascono</h3>
<ul><li>Un'oasi nuova è "giovane" finché non si riempie al {fmt(C.OASIS_MATURE*100)}%; poi diventa matura.</li>
<li>Un'oasi matura svuotata sotto il {fmt(C.OASIS_DEPLETED*100)}% <b>si secca</b>: diventa deserto e non ricresce più.</li>
<li>Al suo posto nasce una nuova oasi, vuota, in un'area diversa: a una distanza da {C.OASIS_JUMP[0]} a
{C.OASIS_JUMP[1]} pixel da quella seccata. Essendo senza batteri, riceve la ricrescita e si riempie.</li></ul>
<h3>Attraversare il deserto: il profumo delle oasi</h3>
<p>I sensi normali arrivano a poche decine di pixel. Quando un batterio è nel deserto e intorno non sente
nessun cibo, segue il <b>profumo delle oasi</b> (chemiotassi a lunga distanza): la direzione in cui c'è più
cibo, sommando tutte le oasi pesate per quantità di cibo diviso la distanza al quadrato. Questo profumo
entra negli stessi sensi "cibo davanti/sinistra/destra", quindi il cervello lo usa senza bisogno di nuovi
ingressi. Attraversare il deserto resta rischioso: chi finisce l'energia può fermarsi a riposare e ripartire,
ma molti muoiono prima di arrivare.</p>
<p><b>Cibo extra.</b> Il click sinistro aggiunge una macchia di cibo con raggio {C.FOOD_CLICK_RADIUS} celle.</p>

<h2 id="batterio">Il batterio</h2>
<p>Ogni batterio è disegnato come un bastoncello (bacillo) orientato nella direzione in cui nuota.</p>
<ul>
<li><b>Colore</b>: i <b>vegetariani</b> hanno il colore del loro gene <i>colore</i> (giallo-verde, azzurro, blu, viola), quindi batteri imparentati hanno colori simili. Il <b>rosso</b> è riservato ai <b>carnivori</b>, che hanno anche un bordo chiaro.</li>
<li><b>Linee rosse scure</b>: collegamenti radio tra carnivori (chi riceve la posizione di una preda da un compagno).</li>
<li><b>Luminosità</b>: proporzionale all'energia rispetto al massimo. Un batterio scuro sta morendo di fame.</li>
<li><b>Flagello</b>: la "coda", lunga {fmt(C.TAIL_LENGTH)} pixel; ondeggia, e diventa bianca durante lo scatto.</li>
<li><b>Occhi</b>: due occhi sul davanti. Le pupille guardano dove il batterio sta per andare (la direzione
attuale più la rotazione decisa dal cervello); un carnivoro che vede una preda la fissa. Ogni tanto sbattono le palpebre.</li>
<li><b>Nucleoide</b>: il puntino chiaro al centro.</li>
<li><b>Dimensione</b>: il raggio, che cresce da {fmt(C.MIN_RADIUS)} fino alla taglia di divisione.</li>
<li><b>Sagome grigie con gli occhi a X</b>: cadaveri. Rimpiccioliscono mentre vengono mangiati e sbiadiscono man mano che si decompongono.</li>
</ul>
<p>Ogni batterio ha: posizione, direzione, velocità, <b>energia</b>, <b>raggio</b>, <b>età</b>,
<b>generazione</b> (quante divisioni lo separano dai fondatori), un genoma e un cervello.
La colonia parte con {C.START_BACTERIA} batteri al centro del campo; il tetto massimo è {C.MAX_BACTERIA}.</p>

<h2 id="ciclo">Un tick di vita</h2>
<p>A ogni tick (passo di simulazione) ogni batterio esegue, in ordine:</p>
<ol class=steps>
<li><b>Percepire</b> – legge i suoi 8 sensi.</li>
<li><b>Pensare</b> – il cervello trasforma i sensi in due comandi: rotazione e spinta.</li>
<li><b>Muoversi</b> – ruota (al massimo {fmt(C.MAX_TURN)} radianti per tick, più un piccolo tremolio casuale, il moto browniano) e accelera fino a
<code>spinta × velocità_max × movimento</code> (il moltiplicatore delle frecce SU/GIÙ, ×{fmt(C.CARNIVORE_SPEED_FACTOR)} per i carnivori). L'attrito del liquido conserva il {fmt(C.FRICTION*100)}% della velocità a ogni tick. Sui bordi rimbalza.</li>
<li><b>Mangiare</b> – preleva nutriente dalla cella sotto di sé.</li>
<li><b>Consumare</b> – paga il costo del metabolismo.</li>
<li><b>Crescere</b> – se ha energia in eccesso, aumenta il raggio.</li>
<li><b>Morire</b> – se l'energia è finita o è troppo vecchio.</li>
</ol>
<p>Poi il mondo calcola gli urti e l'affollamento, fa dividere i batteri pronti, ricicla i morti e fa ricrescere il cibo.</p>

<h2 id="energia">Energia e metabolismo</h2>
<h3>Mangiare</h3>
<div class=formula>prelievo  = min({fmt(C.EAT_RATE)} × raggio, cibo nella cella)
energia  += prelievo × {fmt(C.FOOD_TO_ENERGY)} × efficienza</div>
<p>I batteri più grandi mangiano più in fretta. L'energia ha un tetto che cresce con la taglia:</p>
<div class=formula>energia massima = 20 + 3 × raggio²</div>
<h3>Metabolismo (costo per tick)</h3>
<div class=formula>costo = {fmt(C.BASE_METABOLISM)} × raggio² × riposo     (vivere: cresce con l'area; riposo = {fmt(C.REST_METABOLISM)} da fermo, 1 altrimenti)
      + {fmt(C.MOVE_COST)} × velocità² × raggio      (nuotare)
      + {fmt(C.SENSE_COST)} × raggio_percezione       (sensori)
      + {fmt(C.SPEED_TRAIT_COST)} × velocità_max            (mantenere i flagelli)
      + {fmt(C.EFFICIENCY_TRAIT_COST)} × efficienza              (mantenere gli enzimi)
(tutto × {fmt(C.CARNIVORE_METABOLISM)} per i carnivori)</div>
<p>Questi costi creano dei <b>compromessi</b>: un batterio veloce trova più cibo ma consuma di più; uno grande
mangia di più ma costa di più tenerlo in vita.</p>

<h2 id="acqua">Acqua e sete</h2>
<p>In ogni zona fertile ci sono {C.PONDS_PER_CLUSTER} <b>pozze d'acqua</b> (dischi blu, raggio da {C.POND_RADIUS[0]} a
{C.POND_RADIUS[1]} pixel), al bordo delle oasi. Le pozze sono fisse e non si esauriscono; si vedono anche sulla minimappa.</p>
<ul><li>Ogni batterio ha una <b>riserva d'acqua</b> da 0 a 100%: nasce pieno e la figlia eredita la riserva della madre.</li>
<li>La riserva cala di {fmt(C.WATER_LOSS*100)}% per tick (una riserva piena dura {round(1/C.WATER_LOSS)} tick).</li>
<li>Dentro una pozza, o sulla riva entro {C.WATER_SHORE} pixel dall'acqua, il batterio <b>beve</b>: +{fmt(C.WATER_DRINK*100)}% per tick.
Chi ha cominciato a bere continua finché la riserva arriva al {fmt(C.WATER_FULL*100)}%.</li>
<li>Sotto il {fmt(C.WATER_SEEK*100)}% un vegetariano ha sete: va verso la pozza più vicina e, arrivato, si ferma a bere.
Un carnivoro con sete finisce prima la caccia in corso, a meno che la riserva scenda sotto il {fmt(C.WATER_URGENT*100)}%.</li>
<li>Con la riserva a zero il batterio si disidrata: perde {fmt(C.THIRST_DAMAGE)} energia per tick e, quando l'energia finisce,
muore <b>di sete</b> (anche un vegetariano: il letargo non salva dalla sete).</li></ul>
<div class=box><b>Cosa si osserva.</b> Le pozze diventano punti di passaggio obbligati: i vegetariani assetati ci si
raccolgono, e i carnivori ci trovano prede. Nel pannello si contano gli assetati e i morti di sete.</div>

<h2 id="scatto">Scatto, riposo e letargo</h2>
<p>Il consumo di energia dipende dalla <b>velocità</b>: il costo del nuoto cresce con il <i>quadrato</i> della
velocità, quindi andare al doppio della velocità costa quattro volte tanto. Il cervello sceglie a ogni tick
come muoversi:</p>
<ul>
<li><b>Scatto</b>: la terza uscita del cervello aumenta la velocità fino al +{fmt(C.SPRINT_BONUS*100)}%. Serve a
scappare (o a inseguire), ma consuma molto di più. Si vede dalla coda che diventa bianca.</li>
<li><b>Rallentare</b>: con poca energia l'istinto riduce la spinta, per risparmiare.</li>
<li><b>Fermarsi</b>: se la spinta va a zero il batterio si ferma. Si fermano anche per mangiare dove il cibo abbonda.</li>
</ul>
<p><b>Riposo.</b> Un batterio è fermo quando la sua velocità è sotto {fmt(C.REST_SPEED)}. Da fermo:</p>
<ul>
<li>sotto il {fmt(C.REST_RECOVERY_CAP*100)}% dell'energia massima si <b>ricarica</b> (una piccola riserva per ripartire, non
abbastanza per crescere): un <b>vegetariano</b> fermo non consuma nulla e recupera il {fmt(C.VEG_REST_GAIN*100)}% dell'energia
massima per tick (da zero al {fmt(C.REST_RECOVERY_CAP*100)}% servono circa {round(C.REST_RECOVERY_CAP/C.VEG_REST_GAIN)} tick);
un <b>carnivoro</b> recupera {fmt(C.REST_RECOVERY)} energia per tick meno il suo metabolismo;</li>
<li>sopra quella soglia il metabolismo di base scende al {fmt(C.REST_METABOLISM*100)}%;</li>
<li>non cresce: per crescere e dividersi deve mangiare.</li>
</ul>
<p><b>Sfinimento.</b> Un vegetariano con meno del {fmt(C.EXHAUSTED*100)}% di energia si ferma da solo a recuperare,
qualunque cosa decida il cervello. Fugge comunque se vede lui stesso un carnivoro, ma non per un allarme passato dai compagni.</p>
<p><b>Letargo.</b> Un vegetariano che arriva a energia zero non muore di fame: entra in <b>letargo</b>. Resta immobile
con gli occhi chiusi per {C.DORMANCY_TICKS} tick (e i carnivori possono mangiarlo, come una spora), senza consumare energia né acqua, poi si risveglia con il
{fmt(C.DORMANCY_WAKE_ENERGY*100)}% dell'energia massima. Durante il letargo invecchia e può essere mangiato. Il pannello
conta i batteri in letargo; la scheda del batterio selezionato mostra a che punto è.</p>
<p><b>Risveglio per il cibo.</b> Dopo almeno {C.DORMANCY_LOOK_MIN} tick di letargo, ogni {C.DORMANCY_LOOK_EVERY} tick il batterio
si guarda intorno: sotto di sé e in 8 direzioni, fino a metà e fino al limite della sua vista ({C.VEG_VIEW} pixel,
{C.SENTINEL_VIEW} per le vedette). Se vede una cella con almeno {fmt(C.DORMANCY_FOOD_WAKE)} di cibo, si riprende subito con il
{fmt(round(C.DORMANCY_FOOD_ENERGY*100))}% dell'energia massima (abbastanza per non sentirsi sfinito), si gira verso il posto
con più cibo, se lo ricorda e ci va a mangiare per ricaricarsi.</p>
<div class=box><b>Il compromesso.</b> Fermarsi salva un batterio dalla fame, ma un vegetariano fermo è una preda
facile. Un carnivoro affamato invece può fermarsi e aspettare: un agguato.</div>

<h2 id="crescita">Crescita e divisione</h2>
<h3>Crescita</h3>
<p>Se l'energia supera {fmt(C.GROWTH_MIN_ENERGY)} e il batterio non ha ancora raggiunto la taglia di divisione,
il raggio aumenta di {fmt(C.GROWTH_RATE)} per tick, al costo di {fmt(C.GROWTH_ENERGY_COST)} energia per pixel di raggio.</p>
<h3>Divisione (scissione binaria)</h3>
<p>Un batterio si divide quando sono vere tutte e tre le condizioni:</p>
<ul><li>raggio ≥ taglia di divisione (gene);</li><li>energia ≥ {fmt(C.DIVISION_MIN_ENERGY)};</li>
<li>sono passati almeno {C.DIVISION_COOLDOWN} tick dall'ultima divisione.</li></ul>
<p>La madre scompare e nascono due figlie, una davanti e una dietro, che nuotano in direzioni opposte:</p>
<div class=formula>energia figlia = (energia madre − {fmt(C.DIVISION_COST)}) / 2
raggio figlia  = raggio madre / √2     (metà dell'area, minimo {fmt(C.MIN_RADIUS)})
generazione    = generazione madre + 1</div>
<p>Ogni figlia riceve una copia del genoma e del cervello <b>con mutazioni</b>.</p>

<h2 id="morte">Morte</h2>
<ul><li><b>Fame</b>: l'energia scende a zero (solo i carnivori: un vegetariano va in <a href="#scatto">letargo</a>).</li>
<li><b>Sete</b>: l'energia finisce mentre la riserva d'acqua è vuota.</li>
<li><b>Tossine</b> e <b>rifiuti</b>: l'energia finisce per avvelenamento (vedi <a href="#ambiente">Ambiente realistico</a>).</li>
<li><b>Fago</b>: il batterio infettato esplode. <b>Spora</b>: una spora che non germina per troppo tempo.</li><li><b>Vecchiaia</b>: l'età supera il gene <i>età massima</i> (× {fmt(C.CARNIVORE_LIFESPAN_FACTOR)} per i carnivori).</li>
<li><b>Mangiato</b>: inghiottito da un carnivoro. Non lascia cadavere: la sua energia passa al carnivoro.</li></ul>
<p>Negli altri casi resta un <b>cadavere</b> sul campo per {C.CORPSE_TICKS} tick (vedi <a href="#cadaveri">Cadaveri e saprofagi</a><a href="#cannibali">Cannibali</a><a href="#allarme">Allarme dei vegetariani</a>).
Quando scade, quel che ne resta si decompone e torna nutriente nelle 9 celle intorno:</p>
<div class=formula>nutriente restituito = {fmt(C.DEATH_RECYCLE)} × raggio² / 20 × (energia rimasta / energia iniziale del cadavere)</div>

<h2 id="genoma">Il genoma</h2>
<p>Ogni batterio porta questi geni. I fondatori li hanno vicini al valore iniziale, con piccole differenze casuali.</p>
{tabella_geni()}

<h2 id="mutazioni">Mutazioni ed evoluzione</h2>
<p>Alla nascita, ogni gene ha il {fmt(C.MUTATION_RATE*100)}% di probabilità di mutare. La mutazione aggiunge un
valore casuale (gaussiano) con ampiezza pari al {fmt(C.MUTATION_STRENGTH*100)}% dell'intervallo del gene; il
risultato viene tenuto tra il minimo e il massimo.</p>
<p>Anche il cervello muta: ogni peso della rete ha il {fmt(C.BRAIN_MUTATION_RATE*100)}% di probabilità di
cambiare di un valore casuale con deviazione {fmt(C.BRAIN_MUTATION_STRENGTH)}.</p>
<div class=box><b>Cosa si osserva.</b> Nelle prove la colonia si stabilizza in un equilibrio con il cibo, e nel giro
di qualche migliaio di tick la velocità e l'efficienza medie salgono mentre la taglia di divisione scende: la
selezione premia chi raggiunge il cibo prima e si riproduce più spesso. I valori medi sono nel pannello a destra.</div>

<h2 id="carnivori">I carnivori</h2>
<p>I carnivori sono batteri <b>mutati</b> che mangiano altri batteri. Non esistono all'inizio: nascono da
vegetariani per mutazione.</p>
<h3>Come nasce un carnivoro</h3>
<p>Quando un vegetariano si divide, ogni figlia può diventare carnivora con probabilità:</p>
<div class=formula>{fmt(C.CARNIVORE_MUTATION_STRESS*100)}%  se la madre si divide in carestia (nutriente nella cella &lt; {fmt(C.STARVATION_FOOD)})
{fmt(C.CARNIVORE_MUTATION_BASE*100)}%  in condizioni normali</div>
<p>È la regola "quando il cibo scarseggia può comparire la mutazione": i batteri affamati mutano di più
(come nella risposta SOS dei batteri reali). La mutazione è ereditaria: le figlie di un carnivoro sono
carnivore, salvo una rara retromutazione ({fmt(C.CARNIVORE_REVERT*100)}% per figlia).</p>
<h3>Punti di forza</h3>
<ul><li><b>Metabolismo lento</b>: essendo più lenti consumano solo il {fmt(C.CARNIVORE_METABOLISM*100)}% di un vegetariano.</li>
<li><b>Vita lunga</b>: vivono {fmt(C.CARNIVORE_LIFESPAN_FACTOR)} volte più a lungo di un vegetariano con lo stesso gene <i>età massima</i>.</li>
<li><b>Branco</b>: comunicano e collaborano (vedi sotto).</li></ul>
<h3>Punti deboli</h3>
<ul><li><b>Più lenti</b>: nuotano al {fmt(C.CARNIVORE_SPEED_FACTOR*100)}% della loro velocità genetica, quindi
da soli faticano a raggiungere un vegetariano.</li>
<li><b>Solo prede</b>: non mangiano i nutrienti delle oasi; vivono solo dei batteri che catturano.</li>
<li><b>Digestione</b>: dopo un pasto non possono cacciare per {C.CARNIVORE_DIGEST} tick.</li></ul>
<h3>Caccia</h3>
<p>Un carnivoro ha una vista migliore dei vegetariani: "vede" la preda più vicina entro {C.CARN_VIEW} pixel
(un vegetariano vede solo a {C.VEG_VIEW} pixel) e la punta. Se la tocca e la preda non è troppo
grande, la inghiotte. Non serve toccarla del tutto: con un <b>balzo</b> la cattura già a {fmt(C.CATCH_REACH)} volte
la distanza di contatto.</p>
<div class=formula>taglia massima preda = raggio × ({fmt(C.PREY_SIZE_RATIO)} + {fmt(C.PACK_SIZE_BONUS)} × alleati entro {C.PACK_RADIUS} px)
energia del pasto    = (energia preda + {fmt(C.PREY_BIOMASS)} × raggio_preda²) × {fmt(C.PREDATION_EFFICIENCY)}</div>
<h3>Intelligenza di branco</h3>
<ol class=steps>
<li><b>Richiamo</b>: un carnivoro che vede una preda la segnala a tutti i carnivori entro {C.COMM_RADIUS} pixel.</li>
<li><b>Passaparola</b>: chi riceve il richiamo lo ripete ai suoi vicini, fino a {C.CALL_HOPS} passaggi. Così il richiamo
arriva fino a circa {C.COMM_RADIUS * (C.CALL_HOPS + 1)} pixel e raduna tutto il branco.</li>
<li><b>Convergenza</b>: un carnivoro che non vede prede si dirige verso la preda del richiamo più diretto (meno passaggi)
e del compagno più vicino. Così il branco si raduna intorno alla stessa preda arrivando da direzioni diverse.</li>
<li><b>Prede più grandi in gruppo</b>: ogni alleato vicino aumenta del {fmt(C.PACK_SIZE_BONUS*100)}% la taglia di preda catturabile.</li>
<li><b>Condivisione</b>: chi cattura la preda tiene il {fmt((1-C.PACK_SHARE)*100)}% del pasto e divide il {fmt(C.PACK_SHARE*100)}% tra i compagni in contatto radio.</li>
</ol>
<div class=box><b>Cosa si osserva.</b> I carnivori compaiono già nei primi mille tick, nelle zone spolpate.
Con il metabolismo al {fmt(C.CARNIVORE_METABOLISM*100)}% e la vita {fmt(C.CARNIVORE_LIFESPAN_FACTOR)} volte più lunga
muoiono di fame molto lentamente, ma possono nutrirsi solo di prede: nelle prove crescono fino a circa metà
della colonia (circa 600 carnivori e 600 vegetariani dopo 7.000 tick) e le due specie convivono. I vegetariani nascono con un istinto di fuga
(scatto e svolta dal lato opposto al pericolo) che l'evoluzione può affinare.</div>

<h2 id="cadaveri">Cadaveri e saprofagi</h2>
<h3>I cadaveri</h3>
<p>Un batterio morto di fame o di vecchiaia lascia un cadavere che resta sul campo per <b>{C.CORPSE_TICKS} tick</b>
(parametro <code>CORPSE_TICKS</code>). Contiene energia:</p>
<div class=formula>energia del cadavere = {fmt(C.CORPSE_ENERGY)} × raggio² + energia che aveva alla morte</div>
<p>I batteri mangiati da un predatore non lasciano cadavere, e nemmeno le madri che si dividono.</p>
<h3>Predatori e saprofagi: il gene dieta</h3>
<p>Ogni batterio ha il gene <b>dieta</b> (da 0 a 1). Nei vegetariani non serve a nulla, ma i carnivori lo usano:
0 = <b>predatore</b> puro (caccia prede vive), 1 = <b>saprofago</b> puro (mangia cadaveri). Quando un vegetariano
muta in carnivoro, la sua dieta viene estratta a caso, quindi nasce già più cacciatore o più saprofago; poi muta
come gli altri geni.</p>
<div class=formula>resa sulle prede    = {fmt(C.DIET_MIN_SKILL)} + {fmt(1-C.DIET_MIN_SKILL)} × (1 − dieta)^{fmt(C.DIET_EXPONENT)}
resa sui cadaveri   = {fmt(C.DIET_MIN_SKILL)} + {fmt(1-C.DIET_MIN_SKILL)} × dieta^{fmt(C.DIET_EXPONENT)}</div>
<p>Con l'esponente {fmt(C.DIET_EXPONENT)} conviene specializzarsi: un carnivoro "a metà" rende poco in entrambe le cose.
Chi ha dieta sotto {fmt(C.DIET_SPLIT)} è contato come predatore (rosso vivo), gli altri come saprofagi (rosso scuro).</p>
<h3>Come mangiano</h3>
<ul><li>Ogni carnivoro guarda prede e cadaveri entro {C.CARN_VIEW} pixel. Il <b>predatore</b> punta la preda (se non ce n'è, il cadavere);
il <b>saprofago</b> punta il cadavere (se non ce n'è, la preda).</li>
<li>Toccando un cadavere ne stacca {fmt(C.SCAVENGE_RATE)} × raggio di energia per tick, moltiplicata per la resa sui cadaveri.
Non serve la pausa di digestione.</li>
<li>Anche i cadaveri vengono segnalati via radio ai compagni, come le prede.</li>
<li>La resa sulle prede vive moltiplica l'energia del pasto di caccia.</li></ul>
<div class=box><b>Cosa si osserva.</b> Nelle prove (10.000 tick) vegetariani e carnivori si equilibrano intorno a metà
e metà; i carnivori si dividono tra predatori e saprofagi, e le diete si spostano verso gli estremi (più batteri
vicino a 0 e a 1 che a metà).</div>

<h2 id="cannibali">Cannibali</h2>
<p>Un <b>cannibale</b> è un carnivoro che può mangiare anche gli altri carnivori, come se fossero prede.</p>
<h3>Come nasce</h3>
<p>Quando un carnivoro si divide, ogni figlia carnivora può diventare cannibale:</p>
<div class=formula>{fmt(C.CANNIBAL_MUTATION_STRESS*100)}%  se i carnivori sono in difficoltà (odore di prede vegetariane &lt; {fmt(C.CANNIBAL_PREY_SCARCE)} dove si divide la madre)
{fmt(C.CANNIBAL_MUTATION_BASE*100)}%  in condizioni normali</div>
<p>La mutazione è ereditaria; una figlia di cannibale torna carnivoro normale con probabilità {fmt(C.CANNIBAL_REVERT*100)}%.
Predatore o saprofago dipende sempre dal gene dieta: esistono predatori cannibali e saprofagi cannibali.</p>
<h3>Priorità ai vegetariani</h3>
<ul><li>Se un cannibale vede una preda vegetariana, punta quella, anche se c'è un carnivoro più vicino.</li>
<li>Solo se non vede vegetariani punta il carnivoro più vicino (o un cadavere, se è saprofago).</li>
<li>Tra le segnalazioni radio dei compagni, un cannibale sceglie una preda vegetariana se ce n'è almeno una;
i carnivori normali ignorano le segnalazioni di carnivori da inseguire.</li>
<li>Per catturare un carnivoro valgono le stesse regole di taglia e di digestione delle prede normali.</li></ul>
<h3>Difendersi</h3>
<p>I carnivori normali usano i sensi di pericolo per l'<b>odore dei cannibali</b> (i vegetariani per l'odore di
tutti i carnivori), quindi l'istinto di fuga funziona anche per loro. I cannibali non temono nessuno.</p>
<p>Sulla mappa i cannibali hanno il <b>bordo giallo</b>; sulla minimappa sono punti gialli. Il pannello conta i
cannibali e la scheda del batterio selezionato dice "CANNIBALE" e se sta puntando un carnivoro.</p>
<div class=box><b>Cosa si osserva.</b> Nelle prove i primi cannibali compaiono intorno ai 2.000 tick, quando i carnivori
sono già tanti e le prede si fanno rare. Restano una minoranza (circa 30-50, il 3-5% dei carnivori), ma in
8.000 tick hanno mangiato circa 460 carnivori: tengono a freno la popolazione dei carnivori senza sostituirla.</div>

<h2 id="onnivori">Onnivori (solo versione C++)</h2>
<p>Una specie a sé, soprattutto carnivora: <b>arancione con il bordo verde</b>. Caccia i vegetariani come i carnivori, ma
con un branco e un richiamo suoi. Se non vede prede (e nessun compagno gliene segnala) e ha fame, mangia anche il
<b>cibo vegetale</b>; appena compare una preda smette e torna a cacciare.</p>
<ul><li><b>Un decimo dell'energia</b>: la stessa quantità di cibo rende dal vegetale un decimo di quanto renderebbe presa
da una preda. Non servono enzimi: conta solo il tipo di cibo.</li>
<li><b>Si vive, ma non ci si moltiplica</b>: per dividersi un onnivoro deve aver preso un po' di energia da prede o
cadaveri. Nella prova, da solo in un'oasi senza prede, dopo 6000 tick stava al 50% di energia; un carnivoro normale all'8%.</li>
<li><b>Come arrivano</b>: un gruppo da fuori, sul bordo dell'oasi con più prede. Se si estinguono, più tardi ne arriva
un altro. Restano sempre onnivori: non nascono da mutazioni dei carnivori e non diventano altro.</li>
<li>Per il resto sono carnivori: stesso metabolismo lento, stessa velocità, vita lunga; i vegetariani ne hanno paura e i
cannibali possono mangiarli.</li></ul>
<table><tr><th>Parametro</th><th>Valore</th><th>Significato</th></tr>
{"".join(f"<tr><td><code>{n}</code></td><td class=num>{v}</td><td>{e(d)}</td></tr>" for n, v, d in cpp_params("OMNI_"))}</table>
<img src="docs/onnivori.png" alt="Un gruppo di onnivori in un'oasi di zuccheri">

<h2 id="terreno">Terreno vario (solo versione C++)</h2>
<p>Intorno alle oasi il terreno non è più tutto uguale. Il batterio selezionato mostra nel pannello dove si trova.</p>
<ul><li><b>Fango</b> (marrone, spesso intorno alle pozze): si nuota piano, ma è umido e si perde meno acqua.</li>
<li><b>Gel</b> (azzurro trasparente): si nuota ancora più piano, ma fa da filtro: tossine e batteriocine arrivano indebolite
e il Bdellovibrio rallenta.</li>
<li><b>Rocce</b>: sono muri. Dentro ci sono <b>cunicoli</b> con un po' di muschio da mangiare: ci passa solo chi è piccolo.
I carnivori sono più ingombranti e restano fuori quasi sempre, e da fuori non vedono chi c'è dentro; i protozoi non entrano mai.</li></ul>
<p>Il terreno si genera con la partita: per cambiarlo si modifica <code>parametri.txt</code> e si ricomincia.</p>
{cpp_table("TERRAIN", "MUD_", "GEL_", "ROCK_", "CAVE_")}
<img src="docs/terreno.png" alt="A sinistra una roccia con i suoi cunicoli, a destra gel e rocce visti da lontano">

<h2 id="forme">Forma del corpo ereditaria (solo versione C++)</h2>
<p>La forma passa alle figlie e muta come gli altri geni. Ogni colonia fondatrice parte con la sua; poi decide la selezione.</p>
<table><tr><th>Forma</th><th>Vantaggio</th><th>Costo</th></tr>
<tr><td>Sfera</td><td>poca superficie: perde meno acqua e assorbe meno tossine</td><td>nuota più piano</td></tr>
<tr><td>Bastoncino</td><td colspan=2>la forma di partenza, senza vantaggi né costi</td></tr>
<tr><td>Bastoncino lungo</td><td>assorbe più cibo; i protozoi spesso non riescono a inghiottirlo</td><td>perde più acqua, assorbe più tossine, gira piano</td></tr>
<tr><td>Spirale</td><td>si avvita: fango e gel quasi non la rallentano</td><td>mangia un po' meno</td></tr>
<tr><td>Flagelli (0–6)</td><td>ognuno dà velocità</td><td>ognuno consuma energia a ogni tick</td></tr></table>
{cpp_table("SHAPES", "SPHERE_", "ROD_", "SPIRAL_", "FLAGELLUM_")}

<h2 id="morbidi">Corpi morbidi (solo versione C++)</h2>
<p>La membrana è fatta di 16 punti legati da molle. Un urto la ammacca dove è arrivato il colpo, l'ammaccatura si allarga
ai punti vicini e poi il corpo vibra e torna in forma. Chi nuota veloce si allunga un po'. Quando un batterio è pronto a dividersi si
<b>strozza</b> al centro per qualche istante, muovendosi piano, e solo alla fine diventa due; se nel frattempo resta senza
energia o acqua ci ripensa e la strozzatura si riapre.</p>
{cpp_table("SOFT_", "DIVIDE_")}

<h2 id="microscopio">Grafica da microscopio (solo versione C++)</h2>
<p>Il tasto <kbd>Y</kbd> cambia l'oculare. Cambia solo il disegno, non le regole.</p>
<ul><li><b>Campo chiaro</b>: sfondo illuminato, corpi trasparenti con membrana, DNA e ribosomi; i grumi di riserva si vedono come puntini chiari.</li>
<li><b>Contrasto di fase</b>: fondo grigio e alone luminoso intorno alle cellule.</li>
<li><b>Fluorescenza</b>: buio, e brilla quello che si è marcato. Il tasto <kbd>8</kbd> cambia il colorante: colonie, velocità, tossine, batteriocine, resistenza, fotosintesi, respirazione, nuoto, capsula, cacciatori di protozoi;
più il gene è forte, più la cellula è luminosa.</li></ul>
<p>Alcuni batteri sono fuori fuoco, come in un vetrino vero. Il disegno costa di più: circa 20–40 millesimi di secondo a fotogramma invece di 2–8.</p>
{cpp_table("MICRO_")}
<img src="docs/microscopio.png" alt="Lo stesso punto in vista normale, campo chiaro, contrasto di fase e fluorescenza">

<h2 id="correnti">Acqua che si muove (solo versione C++)</h2>
<p>Tutto il campo è un velo d'acqua. I fiumi e i vortici la mettono in moto, gira intorno alle rocce e ai muri e non si
accumula da nessuna parte. I vortici nascono, vagano e si spengono.</p>
<ul><li>La corrente <b>trascina i batteri</b>, anche quelli fermi, e sposta lentamente il cibo, le tossine, i rifiuti e i fagi. Il cibo si sposta, ma la quantità totale non cambia.</li>
<li>Chi nuota smuove l'acqua e lascia una <b>scia</b>: chi lo segue da vicino avanza con meno fatica.</li>
<li>Sul campo si vedono pulviscolo che segue la corrente e le scie dietro ai nuotatori.</li></ul>
{cpp_table("CURRENT", "EDDY_", "WAKE_")}

<h2 id="missioni">Missioni (solo versione C++)</h2>
<p><kbd>F2</kbd> apre l'elenco. Ogni missione comincia da un mondo nuovo, preparato apposta. Ogni click che cambia il campo costa un
intervento; meno ne usi, più <b>stelle</b> ricevi (fino a tre). Premi e pennelli sono quelli di sempre.</p>
<table><tr><th>Missione</th><th>Obiettivo</th></tr>
<tr><td>L'ultima famiglia</td><td>Restano 6 batteri di una colonia, con i carnivori vicini: portala a 60</td></tr>
<tr><td>Epidemia</td><td>Elimina il ceppo patogeno con l'antibiotico, o alla fine tienilo sotto i 150 batteri, senza dimezzare i sani. Chi sopravvive a una dose diventa più resistente e lo trasmette alle figlie</td></tr>
<tr><td>L'altra riva</td><td>12 traversate del fiume</td></tr>
<tr><td>Equilibrio</td><td>Almeno 450 vegetariani e 250 carnivori insieme per 1000 tick di fila</td></tr>
<tr><td>Allevatore di spirali</td><td>Porta le spirali a 250</td></tr>
<tr><td>La grande siccità</td><td>Almeno 40 batteri vivi alla fine</td></tr></table>

<h2 id="tempo">Macchina del tempo (solo versione C++)</h2>
<p>La simulazione si fotografa da sola a intervalli regolari. Con <kbd>F3</kbd> si apre la linea del tempo, con ← e → si sceglie un
momento e con <kbd>INVIO</kbd> ci si torna. Il futuro che lasci non va perso: cambia un parametro nella dashboard, lascia
correre, e i grafici mostrano <b>i due futuri uno sopra l'altro</b>, con l'elenco dei parametri diversi. <kbd>F4</kbd> passa da uno
all'altro. Se non cambi niente, il futuro si ripete identico.</p>
{cpp_table("REWIND_")}
<img src="docs/tempo.png" alt="La linea del tempo con i due futuri a confronto">

<h2 id="simbiosi">Simbiosi (solo versione C++)</h2>
<p>Ogni vegetariano ha bisogno di <b>vitamine</b> e di <b>amminoacidi</b>. All'inizio tutti se li fabbricano da soli, e una parte
esce dalla cellula: finisce nell'acqua e ai vicini.</p>
<ol class=steps>
<li><b>Perdita</b>: se un nutriente arriva già da fuori in abbondanza, una figlia può nascere senza la via che lo fabbrica. Risparmia energia, ma da quel momento dipende dagli altri, e fonda una specie nuova.</li>
<li><b>Coppia</b>: chi non fa le vitamine e chi non fa gli amminoacidi si cercano, si nutrono a contatto e insieme rendono di più. Sul campo li unisce un ponte, con i nutrienti in viaggio (azzurro vitamine, arancio amminoacidi).</li>
<li><b>Dipendenza</b>: separati, crescono piano e poi muoiono di <i>carenza</i>. Quando due specie si scambiano abbastanza nutrienti le notizie le dichiarano inseparabili.</li></ol>
<p>Carnivori e onnivori trovano tutto nelle prede. Le due mappe dei nutrienti sono in fondo al giro del tasto <kbd>T</kbd>.</p>
{cpp_table("SYMB")}

<h2 id="enormi">Colonie enormi (solo versione C++)</h2>
<p>Il limite passa da 1.500 a 10.000 batteri, e dove si vive ricresce più cibo. Nelle prove la popolazione si ferma da sola
tra 5.000 e 7.000 batteri, tenuta a freno da carnivori, protozoi, virus e vecchiaia. I sensi, i cervelli, gli occhi, le membrane e il cibo elastico sono calcolati da
tutti i core insieme; la partita è identica, numero per numero, anche con un core solo. Nelle missioni vale il limite normale.</p>
<p>Con tanti batteri ogni tick costa di più: nelle prove, con 4 core, 40–60 millesimi di secondo contro i 14 di 1.300 batteri. Se il computer fatica, abbassa <code>BIG_COLONIES</code> (0 = come prima).</p>
{cpp_table("BIG_", "THREADS")}

<h2 id="multicellulare">Vita multicellulare (solo versione C++)</h2>
<p>Una mutazione rara rende la membrana <b>adesiva</b>: le figlie restano legate, come nel lievito a fiocco di neve, e nasce un corpo.</p>
<ul><li>Il corpo <b>si muove insieme</b> e fa passare energia e acqua da una cellula all'altra.</li>
<li>Da quattro cellule in su <b>si divide i compiti</b>: il <b>soma</b>, all'esterno, nuota e nutre gli altri ma non si divide; il <b>germe</b>, al centro (nocciolo dorato), cresce in fretta e si divide per tutti.</li>
<li>Un corpo è troppo grosso per un carnivoro da solo, e i protozoi non riescono a inghiottirlo.</li>
<li>Arrivato alla sua misura fa <b>gemme</b>: la figlia seguente si stacca e comincia un corpo nuovo.</li>
<li>Adesione, misura e quota di soma si ereditano e mutano. Una cellula che perde l'adesione se ne va. Solo i vegetariani formano corpi.</li></ul>
{cpp_table("MULTI")}
<img src="docs/multicellulare.png" alt="A sinistra un corpo di 22 cellule saldate, con i nuclei dorati del germe; a destra batteri in gruppo">

<h2 id="allarme">Allarme dei vegetariani</h2>
<p>I vegetariani si difendono avvisandosi a vicenda.</p>
<ol class=steps>
<li><b>Avvistamento</b>: un vegetariano che vede un carnivoro entro {C.VEG_VIEW} pixel (la sua vista è corta) dà l'allarme con forza 1 e sa dove si trova il carnivoro.</li>
<li><b>Passaparola</b>: ogni vegetariano entro {C.ALARM_RADIUS} pixel da un compagno in allarme (il doppio dei
{C.COMM_RADIUS} pixel del richiamo dei carnivori, con lo stesso numero massimo di passaggi, {C.ALARM_HOPS}: l'allarme arriva
quindi due volte più lontano) lo sente al
{fmt(C.ALARM_RELAY*100)}% della forza, insieme alla posizione del carnivoro, e al tick dopo lo ripete a sua volta.
L'allarme si propaga a ondate nella colonia, sempre più debole, finché scende sotto {fmt(C.ALARM_MIN)} e non viene più ripetuto.</li>
<li><b>Spegnimento</b>: senza nuove notizie l'allarme cala del {fmt((1-C.ALARM_FADE)*100)}% a ogni tick.</li>
<li><b>Fuga</b>: l'allarme entra nei sensi di pericolo del cervello: "pericolo qui" diventa almeno la forza dell'allarme,
e "pericolo lato" indica da che parte sta il carnivoro. L'istinto fa scattare il batterio e girare dalla parte opposta;
se il carnivoro è proprio davanti, gira deciso da un lato.</li>
</ol>
<p>Sulla mappa i vegetariani in allarme hanno un <b>alone giallo</b> che pulsa e guardano verso il pericolo; linee gialle
tenui mostrano chi ha passato l'allarme a chi. Il pannello conta quanti vegetariani sono in allarme.</p>
<div class=box><b>Cosa si osserva.</b> Nella stessa prova (stesso seme casuale, 7.000 tick) con l'allarme i vegetariani
predati sono scesi da circa 1.035 a 760 e i vegetariani vivi sono saliti da circa 470 a 665, mentre i carnivori sono
scesi da circa 790 a 550.</div>

<h2 id="ambiente">Ambiente realistico</h2>
<p>Oltre al cibo, il campo ha alcuni <b>campi chimici</b> a grana grossa: celle di {C.ENV_CELL}×{C.ENV_CELL} pixel,
aggiornate ogni {C.ENV_UPDATE_EVERY} tick. Con il tasto <kbd>T</kbd> si vedono sopra la mappa.</p>
<h3>1. Chemiotassi</h3>
<p>I nutrienti delle oasi si <b>diffondono</b> intorno ({C.CHEMO_DIFFUSION} passi di diffusione a ogni aggiornamento)
e formano gradienti che arrivano più lontano dei sensi. Ogni vegetariano confronta la concentrazione dove si trova
con quella a {C.CHEMO_PROBE} pixel davanti, a sinistra e a destra, e risale verso la più alta: il segnale si aggiunge
ai sensi del cibo (peso {fmt(C.CHEMO_WEIGHT)}; il segnale è massimo per una differenza di {fmt(C.CHEMO_SCALE)}, così le
briciole di un'oasi svuotata contano poco).</p>
<h3>2. Quorum sensing</h3>
<p>Ogni vegetariano rilascia <b>molecole segnale</b> che si spandono nelle celle vicine. Quando il segnale supera
{fmt(C.QUORUM_THRESHOLD)} (circa quel numero di vegetariani in una cella) il batterio "sente il quorum": sa di essere
in un gruppo numeroso e cambia comportamento.</p>
<h3>3. Biofilm</h3>
<p>Un vegetariano che sente il quorum, sta quasi fermo e si trova dove c'è nutrimento (nutriente diffuso sopra
{fmt(C.BIOFILM_FOOD)}) per {C.BIOFILM_TICKS} tick si attacca agli altri e forma un <b>biofilm</b> (alone verde scuro sotto i batteri):</p>
<ul><li>si muove al {fmt(C.BIOFILM_SPEED*100)}% della velocità;</li>
<li>un attacco di un carnivoro fallisce con probabilità {fmt(C.BIOFILM_PROTECTION*100)}% (e il carnivoro deve riprendersi);</li>
<li>tossine e fagi lo colpiscono solo al {fmt(C.BIOFILM_SHIELD*100)}%;</li>
<li>costa {fmt(C.BIOFILM_COST)} energia per tick per produrre la matrice;</li>
<li>quando il cibo finisce o il quorum si perde, il biofilm si dissolve e i batteri si disperdono.</li></ul>
<h3>4. Spore</h3>
<p>Un vegetariano che va in letargo dove il nutriente diffuso è sotto {fmt(C.SPORE_FOOD)} può diventare <b>spora</b>
(probabilità = gene <i>sporulazione</i>). La spora è un granello marrone: non invecchia, non consuma e non teme
tossine né fagi, ma i carnivori la mangiano come un batterio in letargo. È trasportata a caso dal mezzo ({fmt(C.SPORE_DRIFT)} pixel per tick) e
<b>germina</b> quando il nutriente diffuso torna sopra {fmt(C.SPORE_WAKE_FOOD)}. Dopo {C.SPORE_LIFE} tick muore.</p>
<h3>5. Trasferimento genico orizzontale</h3>
<p>Due batteri dello stesso tipo che si toccano possono scambiarsi geni, come fanno i batteri veri con i plasmidi:
a ogni tick di contatto, con probabilità {fmt(C.HGT_RATE*100)}%, uno riceve una copia di un gene a caso dell'altro
(tutti tranne colore e dieta). Così una resistenza utile si diffonde anche tra linee diverse. Il pannello conta i geni scambiati.</p>
<h3>6. Tossine e resistenza</h3>
<p>Il gene <i>tossine</i> fa rilasciare antibiotici nella cella (gene × raggio² × {fmt(C.TOXIN_EMIT)} / 100 per tick),
che si degradano (×{fmt(C.TOXIN_DECAY)} a ogni aggiornamento) e si spandono. Ogni batterio nella zona perde</p>
<div class=formula>energia persa per tick = tossina × {fmt(C.TOXIN_DAMAGE)} × max(0, 1 − resistenza − tossine proprie) × (biofilm {fmt(C.BIOFILM_SHIELD)})</div>
<p>Produrre tossine costa {fmt(C.TOXIN_COST)} × gene per tick, la resistenza {fmt(C.RESISTANCE_COST)} × gene. Chi muore così muore "di tossine".</p>
<h3>7. Temperatura e pH</h3>
<p>Ogni partita genera due mappe fisse e lisce, <b>temperatura</b> e <b>pH</b>, fatte di {C.ENV_BLOBS} zone calde/fredde e
acide/basiche. Ogni batterio ha una temperatura e un pH preferiti (geni) e paga</p>
<div class=formula>costo extra per tick = {fmt(C.ENV_STRESS_COST)} × ((temperatura − preferita)² + (pH − preferito)²)</div>
<p>(per i carnivori ridotto come il resto del metabolismo). Così linee diverse si adattano a nicchie diverse.</p>
<h3>8. Rifiuti metabolici</h3>
<p>Mangiare produce <b>rifiuti</b>: {fmt(C.WASTE_PER_FOOD)} per unità di cibo, nella cella. Si smaltiscono lentamente
(×{fmt(C.WASTE_DECAY)} a ogni aggiornamento) e:</p>
<ul><li>avvelenano: {fmt(C.WASTE_DAMAGE)} energia per tick per unità di rifiuti;</li>
<li>acidificano: abbassano il pH della zona di {fmt(C.WASTE_ACID)} per unità.</li></ul>
<p>Una colonia che resta troppo a lungo nello stesso posto si avvelena e deve spostarsi.</p>
<h3>9. Batteriofagi</h3>
<p>I <b>fagi</b> sono virus dei batteri. Ogni {C.PHAGE_OUTBREAK_EVERY} tick un'epidemia arriva nella zona più affollata
({C.PHAGE_SEED} fagi). Un batterio in una cella con fagi si infetta con probabilità {fmt(C.PHAGE_INFECT)} × fagi ×
(1 − antifago) per aggiornamento (dimezzata nel biofilm). Infettato diventa violaceo, non si divide più e dopo
{C.PHAGE_LATENCY} tick <b>esplode</b> liberando {C.PHAGE_BURST} nuovi fagi: per questo i fagi colpiscono soprattutto
le zone affollate. I fagi liberi si degradano (×{fmt(C.PHAGE_DECAY)} a ogni aggiornamento). La resistenza (gene
<i>antifago</i>) costa {fmt(C.PHAGE_RES_COST)} × gene per tick.</p>
<p><b>Batteri in letargo.</b> Come le "cellule persistenti" vere, chi è in letargo non è colpito da tossine, rifiuti e fagi.</p>
<p><b>Posti per i carnivori.</b> I vegetariani si dividono solo finché la popolazione è sotto il {fmt(C.VEG_POP_CAP*100)}%
del massimo ({C.MAX_BACTERIA}): il resto è riservato ai carnivori, che altrimenti non troverebbero posto per nascere.</p>

<h2 id="specie">Specie e albero genealogico</h2>
<p>All'inizio tutti i fondatori sono la specie <b>S1</b>. Ogni specie ricorda il genoma del suo fondatore. Quando nasce
una figlia, si misura la sua distanza genetica dal fondatore della sua specie (media degli scarti dei geni, ognuno
riportato da 0 a 1, colore escluso):</p>
<ul><li>se supera {fmt(C.SPECIES_DISTANCE)} la figlia fonda una <b>nuova specie</b>, figlia della precedente;</li>
<li>se cambia dieta (diventa carnivora o cannibale) si unisce a una specie dello stesso tipo già nata dalla sua
specie madre, se le somiglia abbastanza, altrimenti ne fonda una nuova.</li></ul>
<p>Con il tasto <kbd>G</kbd> si apre l'<b>albero genealogico</b>: ogni riga è una specie, dalla nascita (a sinistra)
a oggi o all'estinzione; le linee verticali la legano alla specie madre. Le specie vive hanno la riga spessa e il
numero di individui. Si vedono solo le specie vive e i loro antenati.</p>

<h2 id="cervello">Il cervello (AI)</h2>
<p>Ogni batterio ha una piccola rete neurale: {len(genome.INPUTS)} ingressi → da {C.BRAIN_HIDDEN} a
{C.BRAIN_MAX_HIDDEN} neuroni nascosti (attivazione tanh) → {len(genome.OUTPUTS)} uscite. La forma del cervello cambia con l'evoluzione
e i pesi cambiano anche durante la vita (vedi <a href="#intelligenza">Intelligenza</a>).</p>
<h3>Ingressi (sensi)</h3>
{tabella_sensi()}
<h3>Uscite</h3>
<table><tr><th>Uscita</th><th>Significato</th></tr>
<tr><td><code>rotazione</code></td><td>Da −1 a +1, moltiplicata per la rotazione massima ({fmt(C.MAX_TURN)} rad). Negativa = sinistra.</td></tr>
<tr><td><code>spinta</code></td><td>Da 0 a 1, moltiplicata per la velocità massima (gene). 0 = fermo.</td></tr>
<tr><td><code>scatto</code></td><td>Da 0 a 1: velocità extra fino al +{fmt(C.SPRINT_BONUS*100)}%, a un costo molto più alto.</td></tr>
<tr><td><code>voce</code></td><td>Da −1 a +1: un segnale che sentono i vicini della stessa dieta. Non ha un significato deciso da noi: lo trova l'evoluzione (vedi <a href="#ai">AI avanzata</a>).</td></tr></table>
<h3>Istinto iniziale</h3>
<p>I fondatori non partono da un cervello completamente casuale, altrimenti morirebbero tutti subito. Hanno un
"istinto" minimo, più un po' di rumore casuale:</p>
<ul><li>gira verso il lato con più cibo (per un carnivoro: verso la preda);</li>
<li>nuota se qui c'è poco cibo e hai energia; con poca energia rallenta, con pochissima fermati;</li>
<li>fermati a mangiare dove il cibo abbonda;</li>
<li>se senti odore di carnivori, scatta e gira dalla parte opposta;</li>
<li>con gli occhi: gira verso le cose buone (cibo, acqua, compagni) e lontano da quelle cattive (nemici, muri).</li></ul>
<p> Da lì l'evoluzione può migliorare, cambiare o perfino stravolgere questo comportamento.</p>
<p>Selezionando un batterio con il click, il pannello mostra in tempo reale le due uscite del suo cervello.</p>

<h2 id="intelligenza">Intelligenza</h2>
<h3>1. Memoria a breve termine</h3>
<p>Il cervello riceve tre sensi in più: <code>cibo_trend</code> (il cibo qui sta aumentando o diminuendo rispetto
al tick prima, ×{fmt(C.FOOD_TREND_SCALE)}) e il valore al tick prima di due suoi neuroni nascosti. Così può
"ricordare" cosa stava facendo e capire se sta andando verso il meglio o verso il peggio.</p>
<h3>2. Mappa mentale</h3>
<ul><li>Un vegetariano ricorda il posto più ricco dove è stato (cibo sopra {fmt(C.MEMORY_FOOD_MIN)}). Quando è nel
deserto e non sente cibo, ci torna invece di seguire solo il profumo delle oasi. Se arriva entro
{C.MEMORY_REACH} pixel e il cibo non c'è più, cancella il ricordo; dopo {C.MEMORY_FADE} tick il ricordo svanisce.</li>
<li>Ogni batterio ricorda l'ultima pozza dove ha bevuto e, quando ha sete, torna lì; se non ne conosce nessuna
segue l'umidità verso la più vicina.</li>
<li>Le figlie ereditano la mappa della madre.</li></ul>
<p>Selezionando un batterio si vedono i suoi ricordi: una linea verde verso il cibo ricordato, una blu verso la pozza.</p>
<h3>3. Apprendimento durante la vita</h3>
<p>A ogni tick il cervello aggiunge piccole variazioni casuali alle sue uscite (ampiezza {fmt(C.LEARN_NOISE)}) e se
le segna. Ogni {C.LEARN_EVERY} tick guarda quanta energia ha guadagnato rispetto al solito: se è andata meglio,
rafforza le variazioni provate; se peggio, le indebolisce (apprendimento per rinforzo, velocità {fmt(C.LEARN_RATE)}).
Quello che un batterio impara passa alle figlie insieme al cervello.</p>
<h3>4. Cervello che evolve la forma</h3>
<p>Alla nascita, oltre ai pesi, possono cambiare connessioni e neuroni (in stile NEAT):</p>
<ul><li>aggiungere una connessione ({fmt(C.ADD_CONN_RATE*100)}%) o toglierne una ({fmt(C.DEL_CONN_RATE*100)}%);</li>
<li>accendere un neurone nascosto nuovo ({fmt(C.ADD_NEURON_RATE*100)}%) o spegnerne uno ({fmt(C.DEL_NEURON_RATE*100)}%);
i 4 neuroni dell'istinto non vengono mai spenti.</li></ul>
<p>Ogni connessione costa {fmt(C.BRAIN_CONN_COST)} energia per tick: un cervello più grande deve valere quello che costa.
Il pannello mostra la media di neuroni e connessioni.</p>
<h3>5. Imitazione</h3>
<p>Un giovane (età sotto {C.IMITATE_AGE}) ogni tanto guarda i vicini dello stesso tipo e copia il
{fmt(C.IMITATE_RATE*100)}% del cervello di quello più in forma (con almeno il 10% di energia in più del suo).</p>
<h3>6. Ruoli nel branco</h3>
<p>Il gene <i>aggiramento</i> divide i carnivori in due ruoli. L'<b>inseguitore</b> punta dritto la preda.
L'<b>aggiratore</b> mira dove la preda sarà tra {C.FLANK_LEAD} tick, spostato di {C.FLANK_OFFSET} pixel di lato,
per tagliarle la strada; da vicino la attacca dritto. Insieme la accerchiano. Selezionando un aggiratore si vede
una linea rossa verso il punto che punta.</p>
<h3>7. Vedette</h3>
<p>Un vegetariano con il gene <i>vedetta</i> sopra 0.5 (bordo bianco):</p>
<ul><li>vede i carnivori fino a {C.SENTINEL_VIEW} pixel invece di {C.VEG_VIEW}, quindi dà l'allarme prima;</li>
<li>quando ha più di {C.SENTINEL_CROWD} vicini si sposta verso il bordo del gruppo;</li>
<li>mangia al {fmt(C.SENTINEL_EAT*100)}% e non entra nel biofilm: fa la guardia per gli altri.</li></ul>
<h3>8. Mimetismo e inganno</h3>
<ul><li><b>Mimetismo</b>: con il gene <i>mimetismo</i> a 1 un carnivoro lo vede solo entro il
{fmt((1-C.CAMO_MAX)*100)}% della sua vista. Costa {fmt(C.CAMO_COST)} × gene per tick. I batteri mimetici sono più scuri.</li>
<li><b>Falsi allarmi</b>: un vegetariano sul cibo (almeno {fmt(C.DECEIT_FOOD)}) con dei vicini può lanciare un
falso allarme (probabilità {fmt(C.DECEIT_RATE)} × gene <i>inganno</i> ogni {C.ENV_UPDATE_EVERY} tick). L'allarme parte con
forza {fmt(C.DECEIT_TRUST)}: i rivali scappano e lui resta a mangiare. I parenti non ci cascano.</li></ul>
<h3>9. Cooperazione tra parenti</h3>
<p>Due batteri sono <b>parenti</b> se sono della stessa specie e il loro colore (che è un gene) differisce meno di
{fmt(C.KIN_HUE)}. Tra parenti:</p>
<ul><li>un vegetariano con più del {fmt(C.SHARE_GIVER*100)}% di energia che tocca un parente sotto il
{fmt(C.SHARE_TAKER*100)}% gli dona {fmt(C.SHARE_AMOUNT)} energia per tick;</li>
<li>l'allarme passa meglio (+{fmt(C.KIN_ALARM_BONUS*100)}% di forza);</li>
<li>i cannibali non mangiano i parenti;</li>
<li>i falsi allarmi non ingannano i parenti.</li></ul>
<h3>10. Curiosità ed esplorazione</h3>
<p>Con poco cibo intorno e più di metà energia, un batterio parte a esplorare con probabilità
{fmt(C.EXPLORE_CHANCE)} × gene <i>curiosità</i> per tick: per {C.EXPLORE_TICKS} tick nuota in una direzione nuova a caso,
finché trova cibo. Esplorare costa, ma premia quando le oasi si seccano e rinascono altrove.</p>

<h2 id="ai">AI avanzata</h2>
<h3>1. Occhi veri</h3>
<p>Oltre al "naso" (i sensi <code>cibo_*</code>), ogni batterio ha {C.EYE_RAYS} occhi: raggi ogni 45° intorno al corpo, lunghi
quanto la sua vista ({C.VEG_VIEW} pixel per i vegetariani, {C.SENTINEL_VIEW} per le vedette, {C.CARN_VIEW} per i carnivori).
Ogni raggio dice quanto è vicina la cosa più vicina in quella direzione e di che tipo è: cibo (+1; per un carnivoro
sono le prede), acqua (+0.6), compagno (+0.3), muro o bordo del campo (−0.5), nemico (−1). Il valore è vicinanza ×
tipo. Gli occhi si aggiornano ogni {C.EYES_EVERY} tick. Un carnivoro appostato è visto solo a metà distanza; una preda
mimetica o che si finge morta può non essere vista. Selezionando un batterio si vedono i suoi 8 raggi colorati
(verde cibo, blu acqua, grigio compagni e muri, rosso nemici).</p>
<h3>2. Linguaggio che evolve</h3>
<p>Il cervello ha una quarta uscita, la <b>voce</b> (−1..+1). Sotto {fmt(C.VOICE_MIN)} è silenzio. I vicini della stessa
dieta entro {C.VOICE_RADIUS} pixel la sentono come due sensi: <code>voce_sentita</code> (la media) e
<code>voce_lato</code> (da che parte arriva). Parlare costa {fmt(C.VOICE_COST)} × |voce| per tick. Nessuno decide che cosa
vuol dire: all'inizio la voce è casuale, poi l'evoluzione e l'apprendimento possono darle un senso ("pericolo!",
"qui c'è cibo"). Da vicino i batteri che parlano hanno due archetti davanti (azzurri voce positiva, viola negativa).</p>
<h3>3. Prevedere il futuro</h3>
<p>Il cervello ha una piccola parte che, dai neuroni nascosti, prevede tre sensi del tick dopo: cibo qui, pericolo
e affollamento. Al tick dopo confronta la previsione con la realtà: l'errore è la <b>sorpresa</b>, e serve a
imparare a prevedere meglio (velocità {fmt(C.PREDICT_RATE)}). La sorpresa:</p>
<ul><li>è un senso del cervello (<code>sorpresa</code>);</li>
<li>vale come ricompensa nell'apprendimento ({fmt(C.SURPRISE_REWARD)} × sorpresa): è la <b>curiosità intrinseca</b>,
il gusto per le cose nuove;</li>
<li>se resta sotto {fmt(C.BORED)} (niente di nuovo) e il cibo è scarso, il batterio si annoia ed è più facile che parta
a esplorare.</li></ul>
<h3>4. Pianificare il viaggio</h3>
<p>Nel deserto, se non ricorda un posto con cibo, il batterio sceglie l'oasi verso cui andare (e rivede il piano ogni
{C.PLAN_EVERY} tick). Per ogni oasi calcola un punteggio:</p>
<div class=formula>punteggio = cibo dell'oasi / (distanza + {C.PLAN_DIST0}) / (1 + {fmt(C.PLAN_DANGER)} × carnivori nell'oasi) / (1 + batteri / {C.PLAN_CROWD})</div>
<ul><li>stima quanti tick servono (a {fmt(C.PLAN_SPEED*100)}% della velocità massima) e quanta energia costa il viaggio:
se non gli basta (con il {fmt(round((C.PLAN_MARGIN-1)*100))}% di scorta) l'oasi vale un decimo;</li>
<li>se l'acqua non basta per il viaggio, valgono solo le oasi con una pozza entro {C.PLAN_POND_NEAR} pixel;</li>
<li>un carnivoro invece cerca le oasi con più vegetariani e meno carnivori concorrenti.</li></ul>
<p>Arrivato nel cibo il viaggio è finito. Selezionando un batterio, una linea gialla mostra l'oasi scelta.</p>
<h3>5. Ormoni ed emozioni</h3>
<p>Tre livelli interni lenti, che il cervello sente come ingressi e che cambiano il comportamento:</p>
<ul><li><b>Fame</b>: segue piano la mancanza di energia. Un affamato è coraggioso: ignora gli allarmi sentiti più deboli di
fame × {fmt(C.HUNGER_BRAVE)}.</li>
<li><b>Paura</b>: sale di colpo con il pericolo e si spegne piano (×{fmt(C.FEAR_DECAY)} per tick). Dà l'adrenalina:
con paura 1 si nuota il {fmt(round(C.FEAR_BOOST*100))}% più veloce (e si consuma di più).</li>
<li><b>Sazietà</b>: sale mangiando e cala piano. Un batterio sazio rallenta fino al {fmt(round(C.SATIETY_SLOW*100))}% e digerisce
(ma la paura vince sulla sazietà).</li></ul>
<h3>6. Sonno che consolida</h3>
<p>Ogni batterio tiene i {C.EPISODES} momenti più importanti della sua vita (quelli con la ricompensa o la punizione più
forte). Quando dorme li rivive: in <b>letargo</b>, e per i carnivori mentre digeriscono fermi, ogni
{C.SLEEP_REPLAY_EVERY} tick ripassa un ricordo e ne rafforza la lezione (a metà forza, {fmt(C.SLEEP_GAIN)}).</p>
<h3>7. Fiducia e reputazione</h3>
<p>Chi riceve un allarme si segna chi lo ha lanciato per primo e controlla per {C.TRUST_CHECK} tick se il pericolo era
vero (se vede o sente davvero un carnivoro). Se sì, la fiducia in quel compagno sale di {fmt(C.TRUST_UP)}; se no,
scende di {fmt(C.TRUST_DOWN)}. Gli allarmi arrivano con forza × fiducia, e sotto {fmt(C.TRUST_IGNORE)} non si ascoltano più:
i bugiardi vengono smascherati. Ogni batterio ricorda {C.TRUST_MEMORY} compagni e le figlie ereditano la reputazione
che la madre dava agli altri.</p>
<h3>8. Falchi e colombe</h3>
<p>Il gene <i>aggressività</i> divide i vegetariani in <b>falchi</b> (sopra 0.5) e <b>colombe</b>. Quando due vegetariani
non parenti si toccano dove c'è cibo (almeno {fmt(C.CONTEST_FOOD)}):</p>
<ul><li>falco contro colomba: la colomba cede, si allontana e non mangia per {C.YIELD_TICKS} tick;</li>
<li>due falchi: lottano, entrambi perdono {fmt(C.FIGHT_COST)} di energia e il più debole (energia × taglia, con un po' di
caso) se ne va;</li>
<li>due colombe: si dividono il cibo.</li></ul>
<p>La stessa coppia litiga al massimo ogni {C.CONTEST_EVERY} tick. Se ci sono troppi falchi le lotte costano troppo e
conviene essere colombe; con tante colombe conviene essere falchi: l'evoluzione trova da sola l'equilibrio.</p>
<h3>9. Finta morte e trappole</h3>
<ul><li><b>Finta morte</b>: un vegetariano con un carnivoro a meno di {C.FEIGN_DIST} pixel può fingersi morto (probabilità
{fmt(C.FEIGN_CHANCE)} × gene <i>finta morte</i> per tick) per {C.FEIGN_TICKS} tick: diventa grigio con gli occhi a X, fermo e
muto. Un predatore ci casca nell'{fmt(round(C.FEIGN_FOOL*100))}% dei casi e lo ignora; ma un <b>saprofago</b>, che mangia proprio i
cadaveri, non si fa ingannare.</li>
<li><b>Trappole</b>: quando un carnivoro cattura una preda entro {C.TRAP_POND_DIST} pixel da una pozza, impara il posto. Se ha
il gene <i>agguato</i> sopra 0.5 e non vede prede, torna lì e si apposta fermo sulla riva (più scuro): i vegetariani
che vengono a bere lo vedono solo a metà distanza. Il posto si dimentica dopo {C.TRAP_FADE} tick senza catture e
passa alle figlie. Selezionando il carnivoro, una linea arancione mostra la trappola.</li></ul>
<h3>10. Allevamento e arena</h3>
<ul><li><b>Allevamento</b> (selezione artificiale): con il tasto <kbd>6</kbd> ogni click su un batterio lo <b>premia</b>
(energia +{fmt(round(C.BREED_REWARD*100))}% del massimo e taglia da divisione: farà figli subito); con il tasto <kbd>7</kbd> lo
<b>punisce</b> (perde il {fmt(round(C.BREED_PUNISH*100))}% dell'energia). Premiando sempre i batteri che fanno quello che piace a te,
la colonia evolve in quella direzione. La scheda mostra quante volte è stato premiato o punito.</li>
<li><b>Campioni</b>: <kbd>O</kbd> salva geni e cervello del selezionato nella cartella
<code>{C.SAVE_DIR}/{C.CHAMPION_DIR}/</code>.</li>
<li><b>Arena</b>: <kbd>P</kbd> fa gareggiare tutti i campioni salvati in un mondo nuovo (sempre lo stesso, per
essere giusti): {C.ARENA_COPIES} copie di ogni campione più {C.ARENA_COPIES*2} vegetariani comuni (prede per i campioni
carnivori), per {C.ARENA_TICKS} tick. Vince chi ha più discendenti vivi (10 punti l'uno), poi energia e prede. La gara non
cambia la colonia in corso.</li></ul>

<h2 id="gruppo">AI di gruppo e cultura</h2>
<h3>1. Cervello ricorrente</h3>
<p>Oltre alla memoria di un tick, il cervello ha {C.MEM_CELLS} <b>celle di memoria</b> come quelle delle reti LSTM. A ogni
tick una "porta" (calcolata dai sensi) decide quanto della cella tenere e quanto riscrivere con un valore nuovo:</p>
<div class=formula>cella = porta × cella di prima + (1 − porta) × nuovo valore</div>
<p>All'inizio la porta è quasi chiusa (ricordano a lungo); l'evoluzione decide cosa scriverci. Le celle sono due sensi
del cervello (<code>cella_a</code>, <code>cella_b</code>) e passano alle figlie. Così un batterio può ricordare sequenze,
per esempio "poco fa c'era un carnivoro da quella parte".</p>
<h3>2. Attenzione</h3>
<p>Gli 8 occhi non pesano tutti uguale: il cervello ha 8 pesi di attenzione (che evolvono) e in più l'attenzione va da
sola sulle cose vicine o importanti (×{fmt(C.ATTENTION_SALIENCE)}). I pesi sono normalizzati (in media 1), così concentrarsi
su un raggio vuol dire ignorare un po' gli altri; un raggio ignorato tiene almeno il {fmt(round(C.ATTENTION_MIN*100))}% del
segnale. Il raggio su cui è concentrato il batterio selezionato è disegnato più spesso.</p>
<h3>3. Modello degli altri</h3>
<p>Il gene <i>previdenza</i> fa prevedere dove andrà l'altro. Un carnivoro inseguitore mira dove la preda sarà quando la
raggiunge (anticipo = gene × {fmt(C.FORESIGHT_MAX)} × tempo per arrivarci, al massimo {C.FORESIGHT_TICKS} tick); un vegetariano
che vede un carnivoro scappa dal punto dove il carnivoro sta andando, non da dove è adesso.</p>
<h3>4. Cultura</h3>
<p>Quello che un batterio impara in vita (la differenza tra i pesi attuali e quelli con cui è nato) è la sua
<b>cultura</b>. È separata dai geni:</p>
<ul><li>alle figlie la parte genetica arriva con le mutazioni, la cultura arriva così com'è all'{fmt(round(C.CULTURE_KEEP*100))}%;</li>
<li>un adulto (età sopra {C.TEACH_AGE}) in forma ogni tanto <b>insegna</b> a un giovane vicino: il giovane prende il
{fmt(round(C.TEACH_RATE*100))}% della differenza tra il sapere del maestro e il suo;</li>
<li><b>tradizione dei posti</b>: chi sa dove c'è cibo lo racconta ai parenti affamati.</li></ul>
<h3>5. Specializzazione nel biofilm</h3>
<p>Nel biofilm ognuno sceglie un mestiere, secondo il bisogno e il gene <i>casta</i> (un puntino colorato sul dorso):</p>
<ul><li><b>raccoglitore</b> (verde): mangia il {fmt(round((C.FORAGER_EAT-1)*100))}% in più e dona {fmt(C.FORAGER_GIVE)} di energia per tick al
riproduttore che tocca; più è affamato più tende a questo ruolo;</li>
<li><b>riproduttore</b> (rosa): mangia all'{fmt(round(C.BREEDER_EAT*100))}% ma è pronto a dividersi {C.BREEDER_COOLDOWN} volte più in fretta;</li>
<li><b>difensore</b> (arancio): costa {fmt(C.DEFENDER_COST)} per tick; ogni difensore vicino alza del {fmt(round(C.DEFENDER_SHIELD*100))}% la
protezione del biofilm dai carnivori (fino all'{fmt(round(C.DEFENDER_MAX*100))}%). Si sceglie soprattutto quando c'è paura.</li></ul>
<h3>6. Costruzione</h3>
<p>I vegetariani con il gene <i>costruttore</i> sopra 0.5 (probabilità {fmt(C.BUILD_CHANCE)} ogni {C.ENV_UPDATE_EVERY} tick):</p>
<ul><li><b>muri</b>: se vedono un carnivoro mettono un pezzo di muro di matrice a {C.BUILD_DIST} pixel, tra sé e lui
(costo {fmt(C.BUILD_COST)} di energia). I muri fermano tutti e si sgretolano dopo {C.BUILD_WALL_TICKS} tick;</li>
<li><b>orti</b>: con più del {fmt(round(C.FARM_ENERGY*100))}% di energia, vicino a un'oasi ma dove il cibo è quasi finito, seminano
un orto (costo {fmt(C.FARM_COST)}): per {C.FARM_TICKS} tick quella cella fa ricrescere il nutriente fino a {fmt(C.FARM_MAX)}.
Al massimo {C.FARM_LIMIT} orti nel campo. Gli orti sono i quadratini verde oliva.</li></ul>
<h3>7. Scambio e alleanze</h3>
<p>Un vegetariano affamato (fame sopra {fmt(C.TRADE_HUNGER)}) che non sa dove andare chiede a un vicino che ha in mente un
posto con cibo. Se il vicino non è un parente, gli paga {fmt(C.TRADE_PRICE)} di energia per l'informazione e i due diventano
<b>alleati</b> (ognuno ne ricorda {C.ALLY_MAX}). Tra alleati gli allarmi arrivano più forti (+{fmt(round(C.ALLY_ALARM_BONUS*100))}%) e i
falchi non litigano per il cibo.</p>
<h3>8. Evoluzione dei sensi</h3>
<p>Tre geni regolano i sensi, ognuno con un costo per tick proporzionale al gene: <i>vista</i> (portata degli occhi =
vista normale × (0.5 + gene), costo {fmt(C.EYESIGHT_COST)}), <i>udito</i> (portata a cui si sentono le voci, costo
{fmt(C.HEARING_COST)}) e <i>olfatto fine</i> (forza della chemiotassi, costo {fmt(C.SMELL_COST)}). Sotto {fmt(C.SENSE_MIN)} il senso
sparisce e non costa niente: l'evoluzione può far nascere, affinare o perdere un senso, come i pesci delle grotte che
perdono gli occhi. La vista per gli allarmi ({C.VEG_VIEW} e {C.CARN_VIEW} pixel) resta quella decisa.</p>
<h3>9. Gioco e allenamento</h3>
<p>Un giovane (età sotto {C.PLAY_AGE}) con un adulto parente entro {C.PLAY_RADIUS} pixel <b>gioca</b>: prova variazioni del
comportamento {fmt(C.PLAY_NOISE)} volte più grandi (impara di più) e consuma la metà (×{fmt(C.PLAY_COST)}), perché è al sicuro vicino
ai genitori. Da solo torna a comportarsi con prudenza.</p>
<h3>10. Indice di intelligenza</h3>
<p>Ogni {C.IQ_EVERY} tick la colonia viene "misurata" con quattro prove:</p>
<ul><li><b>cibo</b>: energia ricavata dal cibo per vegetariano per tick;</li>
<li><b>fuga</b>: carnivori avvistati per ogni vegetariano mangiato;</li>
<li><b>caccia</b>: prede per carnivoro ogni 1000 tick;</li>
<li><b>previsione</b>: 1 − sorpresa media.</li></ul>
<p>La prima misura (con un po' di caccia) vale 100; il <b>QI della colonia</b> è la media delle quattro prove rispetto a
quella prima misura (ognuna al massimo ×3). Sopra 100 la colonia è diventata più "furba". È nel pannello e nella finestra
dei grafici (<kbd>H</kbd>).</p>

<h2 id="reale">Simulatore realistico (lavoro della notte del 21/12)</h2>
<p>Chicco ha chiesto di trasformare BACTERIALS in un simulatore di batteri iper realistico: tipi di cibo diversi,
colonie concorrenti e alleate, incroci, fiumi, predatori esterni, una dashboard e parametri modificabili mentre la
simulazione gira. Ogni parte è qui sotto.</p>
<h3>Tipi di cibo e ricerca del cibo migliore</h3>
<p>Ogni oasi produce un solo tipo di nutriente (il colore dell'oasi lo dice):</p>
<ul><li><b>zuccheri</b> (verde): {fmt(round(C.FOOD_KIND_SHARE[0]*100))}% delle oasi, energia ×{fmt(C.FOOD_KIND_ENERGY[0])}, li digeriscono tutti;</li>
<li><b>proteine</b> (arancio): {fmt(round(C.FOOD_KIND_SHARE[1]*100))}% delle oasi, energia ×{fmt(C.FOOD_KIND_ENERGY[1])}, servono le <i>proteasi</i>;</li>
<li><b>grassi</b> (giallo): {fmt(round(C.FOOD_KIND_SHARE[2]*100))}% delle oasi, energia ×{fmt(C.FOOD_KIND_ENERGY[2])}, servono le <i>lipasi</i>.</li></ul>
<p>Due geni nuovi, <i>proteasi</i> e <i>lipasi</i>, sono gli enzimi: un batterio digerisce proteine o grassi in proporzione
al gene (almeno il {fmt(round(C.DIGEST_MIN*100))}%), ma ogni enzima costa {fmt(C.ENZYME_COST)} di energia per tick per unità di gene,
come nei batteri veri che producono enzimi solo se conviene. La prima oasi è sempre di zuccheri.</p>
<p><b>Intelligenza nella ricerca del cibo</b>: ogni volta che mangia il batterio impara quanto rende davvero quel tipo
di cibo per lui (velocità {fmt(C.TASTE_LEARN)}) e ne ricava una <b>preferenza</b> (almeno {fmt(C.TASTE_MIN)}). La preferenza
pesa l'odore che segue nel deserto (chemiotassi verso il cibo che rende di più) e la scelta dell'oasi nel piano di
viaggio. I gusti imparati passano alle figlie. Nel pannello: oasi per tipo e gusto medio dei vegetariani; per il
batterio selezionato: enzimi e gusto.</p>

<h3>Colonie concorrenti</h3>
<p>All'inizio nascono {C.COLONIES_START} colonie, ognuna con {C.COLONY_FOUNDERS} fondatori, un nome, un colore e una propria
oasi di zuccheri: {C.COLONY_PER_CLUSTER} intorno al centro della zona fertile centrale (dove c'è un'oasi contesa) e le altre in
un'altra zona. Ogni colonia fondatrice è anche una specie a sé. I figli restano nella colonia della madre. Parenti si è
solo nella stessa colonia.</p>
<p>Le colonie <b>competono</b>: si contendono le oasi (tra stranieri anche le colombe lottano per il cibo) e si combattono
con le <b>batteriocine</b> (gene <i>batteriocine</i>), veleni che ogni colonia rilascia nel suo campo chimico e che
colpiscono solo le colonie non alleate (danno {fmt(C.BACTERIOCIN_DAMAGE)} per unità, ridotto dalla resistenza e dal biofilm).
Chi le produce e i suoi compagni sono immuni, come nei batteri veri. La mappa "colonie (batteriocine)" del tasto
<kbd>T</kbd> mostra i territori: il colore della colonia più velenosa in ogni punto.</p>
<p><b>Rancore e guerre</b>: ogni colonia ricorda chi la avvelena. Sopra {fmt(C.WAR_HOSTILITY)} di rancore le due colonie sono
<b>in guerra</b> e producono il {fmt(round((C.WAR_BOOST-1)*100))}% di batteriocine in più. Il rancore si dimentica piano (×{fmt(C.HOSTILITY_DECAY)} ogni
{C.COLONY_EVERY} tick) e la guerra finisce quando scende sotto il 30% della soglia.</p>
<h3>Alleanze contro il più forte</h3>
<p>Ogni {C.COLONY_EVERY} tick si controllano le colonie. Se la più grande ha più di {fmt(C.ALLIANCE_THREAT)} volte i membri della seconda,
le colonie vicine (centro entro {C.ALLIANCE_RANGE} pixel, almeno due) <b>si alleano contro di lei</b>: tra alleate niente
batteriocine né lotte per il cibo, gli allarmi passano più forti, gli incroci sono {fmt(C.CONJ_ALLY)} volte più facili, e tutte
sono in guerra con la colonia minacciosa. L'alleanza si scioglie quando la minaccia scende sotto {fmt(C.ALLIANCE_END)} volte la
seconda colonia.</p>
<h3>Colonie specializzate</h3>
<p>Ogni colonia fondatrice parte con un gene più alto (+{fmt(round(C.SPECIALTY_BOOST*100))}% del suo intervallo): una specialità.
Le specialità sono:</p>
<ul>{"".join(f"<li><b>{e(k)}</b> (gene <code>{e(v)}</code>)</li>" for k, v in C.SPECIALTIES.items())}</ul>
<p>Cacciatrici di protozoi, nuotatrici e guerriere ci sono sempre. Poi la specialità <b>cambia con l'evoluzione</b>: ogni
{C.COLONY_EVERY} tick è il gene in cui la colonia supera di più la media di tutte le altre.</p>
<h3>Incroci e nuove specie</h3>
<p>Due vegetariani di colonie diverse che si toccano possono <b>incrociarsi</b> (coniugazione con il pilo): probabilità
{fmt(C.CONJ_RATE)} per tick di contatto × gene <i>pilo</i> di entrambi. Chi riceve tiene una copia del genoma dell'altro e, alla
divisione successiva, una delle due figlie nasce <b>ibrida</b>: ogni gene a caso da uno dei due genitori, il cervello a
metà tra i due, il colore in mezzo. Con probabilità {fmt(C.HYBRID_COLONY_CHANCE)} (se le colonie vive sono meno di {C.COLONIES_MAX})
l'ibrido fonda una <b>colonia nuova</b> (con un nome che ricorda le due madri, per esempio "Fiordo (Aur×Bor)") e una
<b>specie nuova</b> nell'albero genealogico. Per {C.HYBRID_GRACE} tick la colonia ibrida è alleata delle due colonie madri,
così non viene uccisa subito dalle loro batteriocine.</p>

<h3>Fiumi che separano le specie</h3>
<p>{C.RIVERS} fiumi larghi {C.RIVER_WIDTH} pixel attraversano tutto il campo con anse ampie fino a {C.RIVER_MEANDER} pixel. Ognuno passa
esattamente tra le case di due colonie vicine, che così restano separate. Nel fiume:</p>
<ul><li>la <b>corrente</b> trascina a valle ({fmt(C.RIVER_FLOW)} pixel per tick × (1 − nuoto));</li>
<li>chi non sa nuotare si sfinisce: perde {fmt(C.RIVER_COST)} × (1 − nuoto)² di energia per tick e se l'energia finisce in acqua
<b>annega</b> (niente letargo);</li>
<li>si può bere; il cibo invece viene portato via.</li></ul>
<p>Il <b>nuoto</b> è il gene <i>nuoto</i> più quello che si <b>impara</b>: ogni attraversamento riuscito aggiunge
{fmt(C.RIVER_SKILL_GAIN)} di abilità (al massimo 1, che vale +{fmt(C.RIVER_LEARN)}), e l'abilità passa alle figlie come cultura
(all'{fmt(round(C.CULTURE_KEEP*100))}%). Con nuoto almeno {fmt(C.SWIM_SAFE)} gli occhi vedono il fiume come acqua; sotto lo vedono come un
muro e il piano di viaggio evita le oasi oltre il fiume (punteggio × {fmt(C.RIVER_PLAN_PENALTY)}). I flagelli costano
{fmt(C.SWIM_COST)} di energia per tick × gene. Così due colonie separate da un fiume evolvono ognuna per conto suo
(<b>speciazione allopatrica</b>) finché una delle due impara ad attraversarlo. Nel pannello: batteri in acqua, annegati e
attraversamenti riusciti.</p>

<h3>Predatori esterni: i protozoi</h3>
<p>Dal tick {C.PROTO_FIRST} arrivano dall'esterno {C.PROTO_START} <b>protozoi</b> (amebe, le grandi cellule viola con il nucleo e
gli pseudopodi). Poi, ogni {C.PROTO_ARRIVE} tick, se ce ne sono meno di {C.PROTO_MIN} ne arrivano altri {C.PROTO_ARRIVE_N}. Un protozoo:</p>
<ul><li>sente i batteri entro {C.PROTO_VIEW} pixel e va verso il più vicino; altrimenti fiuta una zona abitata e ci va
(la cambia ogni {C.PROTO_GOAL_EVERY} tick); velocità {fmt(C.PROTO_SPEED)};</li>
<li>inghiotte (fagocitosi) qualunque batterio che tocca, vegetariano o carnivoro, uno ogni {C.PROTO_DIGEST} tick, e ne
ricava il {fmt(round(C.PROTO_GAIN*100))}% dell'energia; il biofilm respinge il morso nell'{fmt(round(C.PROTO_BIOFILM_SHIELD*100))}% dei casi, le spore nel 50%;</li>
<li>consuma {fmt(C.PROTO_METABOLISM)} per tick, cresce (raggio da {fmt(C.PROTO_RADIUS[0])} a {fmt(C.PROTO_RADIUS[1])}), si divide in due a {fmt(C.PROTO_DIVIDE)}
di energia (al massimo {C.PROTO_MAX} protozoi) e muore di fame o dopo {C.PROTO_LIFE} tick, lasciando nutrienti sul terreno;</li>
<li>i vegetariani che lo vedono danno l'allarme e scappano.</li></ul>
<h3>Batteri cacciatori di protozoi</h3>
<p>I vegetariani con il gene <i>cacciatore</i> sopra {fmt(C.HUNTER_MIN)} non scappano: puntano i protozoi entro {C.HUNTER_VIEW} pixel e a
contatto li avvelenano ({fmt(C.HUNTER_DAMAGE)} × gene di energia per tick, di cui guadagnano il {fmt(round(C.HUNTER_GAIN*100))}%). Se vengono
inghiottiti, con probabilità {fmt(C.HUNTER_SURVIVE)} × gene sopravvivono dentro il protozoo, lo infettano (diventa verdastro e
lento) e dopo {C.HUNTER_INFECT_TICKS} tick lo uccidono: ne escono {C.HUNTER_BURST} nuovi cacciatori, come fa Legionella con le amebe.
Il gene costa {fmt(C.HUNTER_COST)} per tick × gene, quindi conviene solo dove ci sono protozoi.</p>

<h3>Dashboard e parametri in tempo reale</h3>
<p>Il tasto <kbd>TAB</kbd> apre la <b>dashboard</b> a tutto schermo; la simulazione intanto continua (<kbd>SPAZIO</kbd> la mette
in pausa). Schede (click, frecce ←/→ o tasti 1-6):</p>
<ul><li><b>Panoramica</b>: i numeri principali e i grafici di popolazione, colonie, specie e intelligenza;</li>
<li><b>Colonie</b>: tabella con membri, picco, specialità, alleanze (+) e guerre (×), la storia di ogni colonia e i fatti
importanti (alleanze, guerre, ibridi, estinzioni, arrivo dei protozoi);</li>
<li><b>Ecologia</b>: cause di morte, tipi di cibo e gusti, protozoi e cacciatori, fiumi e nuotatori;</li>
<li><b>Evoluzione</b>: il valore medio di ogni gene rispetto al valore iniziale, con la sua storia;</li>
<li><b>Biologia</b>: l'elenco delle migliorie biologiche (vedi sotto) con i contatori in diretta (ossigeno, stagione,
persistenti, sciamatori, fotosintetici...);</li>
<li><b>Parametri</b>: {len(dashboard.PARAMS)} cursori per cambiare le regole mentre la simulazione gira (cibo, metabolismo, mutazioni,
carnivori, tossine, batteriocine, incroci, fiumi, protozoi, apprendimento). Un parametro cambiato diventa giallo; la
lineetta indica il valore iniziale; "Ripristina valori iniziali" torna a quelli di <code>config.py</code>. I cambi non vengono
scritti in <code>config.py</code>.</li></ul>

<h2 id="biologia">Biologia reale: le migliorie numerate</h2>
<p>Oltre alle grandi novità qui sopra, i file <code>biology.py</code> e <code>natura.py</code> aggiungono {len(biology.MIGLIORIE)} regole prese da quello che
succede davvero ai batteri. Sono calcolate su griglie a grana grossa ogni {C.ENV_UPDATE_EVERY} tick (ossigeno, acetato, ferro,
siderofori, esoenzimi, segnali di morte, luce e stagioni) e poi applicate a ogni batterio come fattori su metabolismo,
crescita, velocità e resa del cibo. Nuove mappe con il tasto <kbd>T</kbd>: ossigeno, acetato, ferro, segnali di morte, azoto, umidità, sale.
Nuovi geni: <i>aerobico</i>, <i>fotosintesi</i>, <i>sideroforo</i>, <i>mutatore</i>, <i>pigmento</i>, <i>magneto</i>.
Nuovi eventi (tasto <kbd>V</kbd>): pioggia, ondata di calore, fioritura, metalli pesanti. Il giorno e la notte scuriscono la
vista; l'orologio e la stagione sono in alto.</p>
<p>I nuotatori ora <b>esplorano</b> i fiumi: ogni {C.RIVER_LOOK_EVERY} tick un nuotatore in forze (energia sopra
{fmt(round(C.RIVER_VENTURE_ENERGY*100))}%) guarda entro {C.RIVER_LOOK} pixel e, con probabilità {fmt(C.RIVER_VENTURE)}, si avventura verso
il fiume per {C.RIVER_VENTURE_TICKS} tick per colonizzare l'altra riva.</p>
<h3>Secondo blocco: la natura intorno (natura.py)</h3>
<p>Le {len(natura.MIGLIORIE_NATURA)} migliorie di <code>natura.py</code> sono mescolate nell'elenco sotto, nel loro gruppo:</p>
<ul><li><b>Bdellovibrio</b> (puntini gialli con la coda): dal tick {C.BDELLO_FIRST} arrivano {C.BDELLO_ARRIVE} piccoli batteri predatori,
velocissimi (velocità {fmt(C.BDELLO_SPEED)}), che sentono le prede entro {C.BDELLO_VIEW} px. Entrano nella preda (che diventa un
<b>bdelloplasto</b>: rotondo, fermo, con un puntino giallo dentro) e dopo {C.BDELLO_TICKS} tick la fanno esplodere uscendone in
{C.BDELLO_BURST}. Senza preda muoiono dopo {C.BDELLO_LIFE} tick. I Gram-positivi (gene <i>gram</i> ≥ {fmt(C.GRAM_POSITIVE)}) sono immuni; la capsula
li respinge con probabilità {fmt(C.CAPSULE_BDELLO)} × gene.</li>
<li><b>Fagi temperati</b>: un fago che infetta diventa profago nel {fmt(round(C.LYSOGENY*100))}% dei casi; il lisogeno è immune ad altri fagi e
rende il {fmt(round(C.LYSO_BONUS*100))}% in più, le figlie ereditano il profago; con lo stress (SOS, UV) il profago si risveglia e la
cellula esplode liberando fagi che colpiscono i vicini senza profago. Una cellula resistente infettata può suicidarsi
(probabilità {fmt(C.ABI_CHANCE)} × resistenza ai fagi) per salvare le vicine. Ogni lisi libera cibo.</li>
<li><b>Siringa T6SS</b>: a contatto con un nemico (colonia diversa e non alleata) toglie {fmt(C.T6SS_DAMAGE)} di energia con probabilità
{fmt(C.T6SS_FIRE)} × gene per tick.</li>
<li><b>Azoto</b> (mappa con <kbd>T</kbd>): ogni batterio attivo ne consuma, torna piano verso {fmt(C.N_BASE)}, la pioggia ne porta; gli
azotofissatori ne aggiungono dove manca l'ossigeno. La crescita segue la <b>legge del minimo</b> tra ferro e azoto.</li>
<li><b>Umidità</b> (mappa): alta vicino a pozze e fiumi; nel secco si nuota all'{fmt(round(C.MOIST_MIN_SPEED*100))}% e si perde più acqua;
il caldo fa evaporare fino al {fmt(round(C.EVAPORATION*100))}% in più. <b>Sale</b> (mappa): una salina fissa e le rive delle pozze
d'estate; il gene osmoprotettore protegge.</li>
<li><b>Sorgente calda</b>: un punto più caldo (fino a +{fmt(C.HOT_SPRING_HEAT)}) e ricco di ferro, dove stanno bene i termofili.</li>
<li><b>Acclimatazione</b> (fino a ±{fmt(C.ACCLIM_MAX)} sulla temperatura preferita), <b>shock da freddo</b>, <b>fase stazionaria</b> dopo
{C.RPOS_TICKS} tick di fame (danni al {fmt(round(C.RPOS_PROTECT*100))}%), <b>cannibalismo prima della spora</b>, flagelli che costano meno nel biofilm.</li>
<li><b>Corpi fruttiferi</b>: affamati e in quorum ci si raduna verso il centro della colonia; le spore nate in gruppo invecchiano a
metà velocità. Il <b>vento</b> porta le spore da {C.WIND_MIN} a {C.WIND_MAX} px, anche oltre i fiumi.</li>
<li><b>Genetica</b>: dipendenza dal plasmide (tossina-antitossina), competenza in carestia e trasformazione con il DNA dei cadaveri.</li>
<li><b>Protozoi che evolvono</b>: alla divisione mutano velocità (correre costa) e preferenza per le prede piccole.</li>
<li><b>Osservazione</b>: notizie in diretta sotto l'orologio, record e indice di diversità di Shannon nella scheda Biologia,
<kbd>F12</kbd> per salvare una foto.</li>
<li><b>Terzo blocco</b>: zolfo attorno alla sorgente calda e <b>chemiolitotrofi</b> (gene <i>zolfo</i>, fino a {fmt(C.SULFUR_GAIN)} di energia
per tick senza cibo); cadaveri e protozoi che restituiscono azoto e ferro; fagi che colpiscono di più le specie comuni
(<b>uccidi il vincitore</b>), distrutti dagli UV a mezzogiorno e ingannati dalle vescicole esca dei Gram-negativi; beta-lattamasi
come bene pubblico; resistenza regolata (senza minacce costa il {fmt(round(C.INDUCIBLE_SAVE*100))}%); <b>spegnitori di quorum</b> (gene
<i>spegnitore</i>): dove una colonia ne ha tanti, le altre non formano biofilm; onde di potassio nel biofilm; più batteriocine in
fase stazionaria; tassie verso l'azoto, lontano dal sale e verso l'umido; germinazione scaglionata; vento di stagione; notti fredde
(−{fmt(C.NIGHT_COLD)}) e giorni lunghi d'estate; la pioggia fa fiorire le oasi; i protozoi evitano le prede velenose e vanno in cisti col
freddo; rete alimentare nella scheda Biologia; notizia della prima traversata di ogni colonia.</li></ul>
{elenco_migliorie()}

<h2 id="interazioni">Interazioni tra batteri</h2>
<ul><li><b>Predazione e cooperazione</b>: vedi <a href="#carnivori">I carnivori</a><a href="#cadaveri">Cadaveri e saprofagi</a><a href="#cannibali">Cannibali</a><a href="#allarme">Allarme dei vegetariani</a>.</li>
<li><b>Urti</b>: due batteri non possono passare uno sopra l'altro. Ogni batterio ingombra un cerchio di
{fmt(C.BODY_SCALE)} volte il suo raggio (è un bastoncello). Quando due batteri si toccano vengono separati del tutto
e perdono la velocità diretta uno contro l'altro. Se è un carnivoro che tocca una preda che può mangiare, la inghiotte.</li>
<li><b>Direzione più libera</b>: dopo un urto il batterio prova {C.AVOID_DIRECTIONS} direzioni e sceglie quella con meno
ingombro. Ogni vicino entro {C.AVOID_RADIUS} pixel pesa di più se è vicino e se sta proprio in quella direzione; anche i
bordi del campo contano come ostacoli. A parità preferisce la direzione più simile a quella che aveva. Così il
traffico defluisce invece di creare ingorghi.</li>
<li><b>Affollamento</b>: ogni batterio conta i vicini entro 30 pixel e lo sente come ingresso del cervello.</li>
<li><b>Competizione</b>: indiretta, perché tutti mangiano dallo stesso terreno.</li></ul>

<h2 id="strumenti">Strumenti per osservare e giocare</h2>
<h3>1. Salvataggio e caricamento</h3>
<p><kbd>K</kbd> salva tutta la colonia (batteri, cervelli con quello che hanno imparato, ambiente, specie, storia) in
un file compresso nella cartella <code>{C.SAVE_DIR}/</code>, con data e tick nel nome. <kbd>L</kbd> carica l'ultimo
salvataggio; premendolo ancora si caricano quelli più vecchi, così si possono confrontare colonie diverse.
Si può anche partire da un salvataggio: <code>python main.py --carica {C.SAVE_DIR}/nome.pkl</code>.</p>
<h3>2. Grafici storici</h3>
<p><kbd>H</kbd> apre una finestra con quattro grafici (un punto ogni {C.HISTORY_EVERY} tick, ultimi
{C.HISTORY_FULL_LEN} punti): popolazione (vegetariani, carnivori, cannibali, letargo); specie vive, vedette e
aggiratori (o, con le regioni isolate, la popolazione di ogni regione); geni medi su scala 0–1; cibo totale e
dimensione media del cervello. Le linee arancioni segnano gli eventi ambientali.</p>
<h3>3. Il cervello in diretta</h3>
<p>Con un batterio selezionato, <kbd>B</kbd> mostra la sua rete neurale: a sinistra i {len(genome.INPUTS)} sensi, in
mezzo i neuroni nascosti accesi, a destra le 3 uscite. I nodi si colorano con il loro valore (giallo positivo,
blu negativo), le connessioni con il peso (verde positivo, rosso negativo, più spesse se più forti).</p>
<h3>4. Eventi ambientali</h3>
<p><kbd>V</kbd> scatena un evento a caso; possono anche arrivare da soli (probabilità {C.EVENT_CHANCE:.6f} per tick).
Durante l'evento un avviso arancione in basso mostra quanto manca.</p>
<ul><li><b>Siccità</b> ({C.EVENT_TICKS} tick): il cibo ricresce al {fmt(C.DROUGHT_REGROW*100)}% e l'acqua si perde
{fmt(C.DROUGHT_WATER)} volte più in fretta.</li>
<li><b>Glaciazione</b> ({C.EVENT_TICKS} tick): la temperatura scende di {fmt(C.ICE_AGE_COLD)} ovunque; chi ama il caldo soffre.</li>
<li><b>Inondazione</b> ({C.EVENT_TICKS} tick): le pozze si allargano {fmt(C.FLOOD_PONDS)} volte e un'oasi su tre
perde il {fmt((1-C.FLOOD_WASH)*100)}% del cibo.</li>
<li><b>Pioggia di antibiotici</b>: {fmt(C.ANTIBIOTIC_RAIN)} di tossina in tutto il campo, che poi si degrada:
sopravvive chi ha la resistenza.</li></ul>
<h3>5. Pennelli da "dio"</h3>
<p>I tasti <kbd>1</kbd>–<kbd>5</kbd> scelgono un pennello, <kbd>0</kbd> torna al normale (click = seleziona o cibo).
Un cerchio bianco mostra la grandezza del pennello.</p>
<ul><li><b>1 Oasi</b>: un click crea un'oasi piena di raggio {C.BRUSH_OASIS_RADIUS}.</li>
<li><b>2 Muro</b>: tenendo premuto si disegnano muri (grigi) che nessun batterio attraversa e dove non cresce cibo.</li>
<li><b>3 Acqua</b>: un click crea una pozza di raggio {C.BRUSH_POND_RADIUS}.</li>
<li><b>4 Tossine</b>: tenendo premuto si spargono tossine ({fmt(C.BRUSH_TOXIN)} per pennellata).</li>
<li><b>5 Gomma</b>: tenendo premuto si cancellano muri, tossine, rifiuti e pozze.</li></ul>
<h3>6. Esperimenti in regioni isolate</h3>
<p><kbd>X</kbd> alza due muri a croce che dividono il campo in 4 regioni (NO, NE, SO, SE): le popolazioni non si
incontrano più ed evolvono separate. In basso a sinistra si vede quanti batteri ci sono in ogni regione, e la
finestra dei grafici mostra il loro andamento. Premendo ancora <kbd>X</kbd> i muri spariscono.</p>
<h3>7. Modalità veloce</h3>
<p><kbd>M</kbd> smette di disegnare il campo e fa correre la simulazione il più possibile, mostrando solo i grafici.
Oppure, senza finestra: <code>python main.py --veloce 20000</code> (con <code>--seme N</code> per ripetere la stessa
partita). Alla fine salva la colonia ed esporta i CSV. La velocità dipende dalla popolazione: con pochi batteri
qualche centinaio di tick al secondo, con 1500 batteri circa 20–25.</p>
<h3>8. Esportazione CSV</h3>
<p><kbd>J</kbd> scrive due file nella cartella <code>{C.EXPORT_DIR}/</code>, con separatore punto e virgola e virgola
decimale, pronti per Excel: <code>storico_*.csv</code> (l'andamento nel tempo, una riga ogni {C.HISTORY_EVERY} tick)
e <code>genomi_*.csv</code> (un batterio per riga: specie, tipo, stato, energia, cervello e tutti i geni).</p>
<h3>9. Seguire un batterio</h3>
<p>Con un batterio selezionato, <kbd>I</kbd> fa seguire alla telecamera e apre il suo <b>diario</b>: nascita, specie
fondate, pasti e catture, allarmi, pozze, letargo, spore, biofilm, infezioni, doni tra parenti, imitazioni,
esplorazioni, divisione e morte (ultime {C.DIARY_LEN} righe). Quando si divide, la telecamera passa a una delle figlie.</p>
<h3>10. Suoni</h3>
<p>Suoni leggeri, creati al volo dal programma: un "blip" che sale per una divisione, un tonfo per una cattura,
un cinguettio per un allarme, una nota che scende per una morte (al massimo uno per tipo ogni
{C.SOUND_GAP_MS} ms). <kbd>U</kbd> li accende e spegne; se il computer non ha l'audio si gioca in silenzio.</p>

<h2 id="pannello">Il pannello</h2>
<ul><li>Velocità del tempo e di movimento.</li>
<li>Popolazione divisa in <b>vegetariani</b> (azzurro) e <b>carnivori</b> (rosso), con quanti carnivori sono predatori e quanti saprofagi; cibo totale, nascite, morti per fame, per età e predazione, cadaveri sul campo e cadaveri mangiati; assetati, batteri in letargo e morti di sete; biofilm, quorum, spore,
infetti, geni scambiati, specie vive e nate; morti per tossine, rifiuti e fagi; esploratori, vedette, aggiratori,
dimensione media del cervello e falsi allarmi; falchi, lotte per il cibo e catture con agguato.</li>
<li>Generazione massima raggiunta ed energia media.</li>
<li>Indice di intelligenza della colonia (QI), scambi di informazioni e orti coltivati.</li>
<li>Grafico storico: popolazione (azzurro), carnivori (rosso) e cibo totale (verde).</li>
<li>Scheda del batterio selezionato: tipo, generazione, età, energia, raggio, geni e decisioni dell'AI. Per un carnivoro anche prede catturate, dimensione del branco e cosa sta facendo (vede una preda, segue un compagno, esplora). Per tutti: specie, geni chimici e ambientali, se è nel biofilm, sente il quorum o è infetto, riserva d'acqua, le quattro uscite del cervello (con la voce), fame, paura, sazietà e sorpresa, se è falco o colomba, se ha un piano di viaggio, se si finge morto o è appostato, se è fermo, beve, è in letargo o in scatto, e quanta energia consuma per tick.</li></ul>

<h2 id="parametri">Tutti i parametri</h2>
<p>Questa tabella è generata automaticamente da <code>config.py</code>: i valori sono sempre quelli in uso.</p>
{tabella_parametri()}

<h2 id="cronologia">Cronologia delle regole</h2>
<table><tr><th>Data</th><th>Modifica</th></tr>{cronologia()}</table>
</main></body></html>
"""
    (ROOT / "manuale.html").write_text(pagina, encoding="utf-8")
    print("Scritto", ROOT / "manuale.html")


if __name__ == "__main__":
    genera()
