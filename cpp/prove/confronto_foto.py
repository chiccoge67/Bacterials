"""CONFRONTO DEL DISEGNO: le stesse scene disegnate da pygame e dalla versione C++.

    python confronto_foto.py SEME TICK CARTELLA [--misto] [NOME=VALORE ...]

Scrive CARTELLA/python e CARTELLA/cpp e dice, per ogni scena, quanti pixel
sono diversi. Il carattere è lo stesso solo se c'è DejaVu Sans Mono.
"""
import os
import subprocess
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import numpy as np
import pygame

import confronto

DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono%s.ttf"


def draw_python(seed, ticks, params, mixed, folder):
    w = confronto.python_world(seed, params, mixed)
    import config as C
    C.VIEW_W, C.VIEW_H = 1200, 800
    for _ in range(ticks):
        w.step()
        if mixed:
            confronto.tools(w)
    pygame.init()
    if os.path.exists(DEJAVU % ""):
        pygame.font.SysFont = lambda _n, size, bold=False: pygame.font.Font(DEJAVU % ("-Bold" * bold), size)
    screen = pygame.display.set_mode((C.VIEW_W + C.PANEL_W, C.VIEW_H))
    from dashboard import Dashboard
    from render import OVERLAYS, Renderer
    view = Renderer(screen)
    sel = w.bacteria[len(w.bacteria) // 2]

    def shot(name, zoom, selected=None):
        view.zoom = zoom
        view.center_on(*((selected.x, selected.y) if selected else w.homes[0]))
        view.draw_food(w)
        view.draw_bacteria(w, selected)
        if view.show_tree: view.draw_tree(w)
        if view.show_graphs: view.draw_graphs(w)
        if view.show_brain: view.draw_brain(selected)
        if view.follow: view.draw_diary(selected)
        if view.show_help: view.draw_help()
        view.draw_hud(w)
        view.draw_minimap(w)
        view.draw_panel(w, selected, False, 1, 60, w.move_scale)
        pygame.image.save(screen, os.path.join(folder, name + ".png"))
    shot("zoom1", 1.0)
    shot("zoom3", 3.0, sel)
    shot("zoom05", 0.5)
    shot("zoom02", 0.2)
    shot("tutto", C.ZOOM_MIN)
    view.show_senses = True
    shot("sensi", 1.5, sel)
    view.show_senses = False
    for k in range(1, len(OVERLAYS)):
        view.overlay = k
        shot(f"mappa{k:02d}", 0.1 if k % 2 else 1.0)
    view.overlay = 0
    view.show_tree = True
    shot("albero", 0.1)
    view.show_tree = False
    view.show_graphs = True
    shot("grafici", 0.1)
    view.show_graphs = False
    view.show_brain = view.follow = True
    shot("cervello", 2.0, sel)
    view.show_brain = view.follow = False
    view.show_help = True
    shot("aiuto", 0.1)
    dash = Dashboard(view)
    for k in range(6):
        dash.tab = k
        dash.draw(w)
        pygame.image.save(screen, os.path.join(folder, f"scheda{k + 1}.png"))


def main():
    seed, ticks, folder = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    mixed = "--misto" in sys.argv
    params = [a.split("=") for a in sys.argv[4:] if a != "--misto"]
    ours, theirs = os.path.join(folder, "python"), os.path.join(folder, "cpp")
    os.makedirs(ours, exist_ok=True)
    exe = os.environ.get("FOTO", os.path.join(confronto.HERE, "..", "build", "prova_foto"))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.writelines(f"{n} = {v}\n" for n, v in [*confronto.NEW_RULES.items(), *params])
    subprocess.run([exe, str(seed), str(ticks), theirs, f.name] + ["--misto"] * mixed, check=True)
    os.unlink(f.name)
    draw_python(seed, ticks, params, mixed, ours)
    for name in sorted(os.listdir(ours)):
        a, b = (pygame.surfarray.array3d(pygame.image.load(os.path.join(d, name))).astype(int)
                for d in (ours, theirs))
        diff = np.abs(a - b).max(axis=2)
        print(f"{name:14s} pixel diversi {100 * (diff > 0).mean():6.2f}%   molto diversi {100 * (diff > 40).mean():6.2f}%")


if __name__ == "__main__":
    main()
