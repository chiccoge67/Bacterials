"""Controlla che le regole siano le stesse nelle due versioni: valori di
config.py contro parametri.txt, geni compresi.     python parametri.py"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import config as C


# regole nate dopo il 22/12/2026, quando si è deciso di lavorare solo sulla versione C++
ONLY_CPP = ("FOOD_PUSH", "FOOD_PUSH_SIDE", "FOOD_SPRING", "FOOD_WAVE", "FOOD_WAVE_MIN", "FOOD_DAMPING",
            "FOOD_SHIFT_MAX", "FOOD_SETTLE", "FOOD_SETTLE_MAX",
            "OMNI_FOUNDERS", "OMNI_FIRST", "OMNI_ARRIVE_DIST", "OMNI_RETURN", "OMNI_PLANT_ENERGY", "OMNI_GRAZE_BELOW", "OMNI_GRAZE_STOP",
            "OMNI_MEAT_TO_DIVIDE", "FOOD_SHAPE")
# ...e tutte quelle scritte in parametri_nuovi.def
with open(os.path.join(HERE, "..", "src", "parametri_nuovi.def"), encoding="utf-8") as f:
    ONLY_CPP += tuple(re.findall(r"^[DIA]\((\w+)", f.read(), re.M))
FIXED = {"BRAIN_MAX_HIDDEN", "EYE_RAYS", "MEM_CELLS"}     # nel C++ sono in config.h (danno la forma al cervello)


def flat(v):
    return [x for e in v for x in flat(e)] if isinstance(v, (list, tuple)) else [float(v)]


bad = seen = 0
names = set()
with open(os.path.join(HERE, "..", "parametri.txt"), encoding="utf-8") as f:
    for line in f:
        line = line.split("#")[0]
        if "=" not in line:
            continue
        name, value = (t.strip() for t in line.split("=", 1))
        numbers = [float(t) for t in value.replace(",", " ").split()]
        if name in ONLY_CPP:
            continue
        gene = name.split(".")[-1] if name.lower().startswith("gen") else None
        if gene in C.GENES:
            ours = C.GENES[gene]
        elif hasattr(C, name):
            ours = getattr(C, name)
            names.add(name)
        else:
            print(f"{name}: non c'è in config.py")
            bad += 1
            continue
        seen += 1
        ours = flat(ours)
        if len(ours) != len(numbers) or not all(math.isclose(a, b, rel_tol=1e-8) for a, b in zip(ours, numbers)):
            print(f"{name}: config.py {ours}, parametri.txt {numbers}")
            bad += 1
for name, v in vars(C).items():
    if name.isupper() and isinstance(v, (int, float)) and name not in names | FIXED:
        print(f"{name}: c'è in config.py ma non in parametri.txt")
        bad += 1
print(f"{seen} valori controllati, {bad} diversi")
sys.exit(bad > 0)
