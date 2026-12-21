"""BACTERIALS - simulazione di una colonia di batteri con AI e mutazioni genetiche.

Avvio:            python main.py
Senza grafica:    python main.py --veloce 20000 [--seme 3] [--carica salvataggi/file.pkl]
"""
import argparse
import os
import sys

import config as C


def parse_args():
    p = argparse.ArgumentParser(description="BACTERIALS")
    p.add_argument("--veloce", type=int, metavar="TICK",
                   help="corre TICK tick senza grafica, poi salva ed esporta i CSV")
    p.add_argument("--seme", type=int, help="seme casuale (stessa partita a ogni avvio)")
    p.add_argument("--carica", help="riprende da un salvataggio")
    return p.parse_args()


def main():
    args = parse_args()
    import tools
    if args.veloce:
        tools.run_fast(args.veloce, args.seme, args.carica)
        return
    if args.seme is not None:
        import random
        import numpy as np
        random.seed(args.seme)
        np.random.seed(args.seme)

    import pygame
    from render import Renderer, OVERLAYS, BRUSHES
    from sounds import Sounds
    from world import World

    os.environ.setdefault("SDL_VIDEO_CENTERED", "1")   # finestra al centro dello schermo
    pygame.init()
    pygame.display.set_caption("BACTERIALS")
    # FINESTRA: una frazione dello schermo (WINDOW_W_FRAC × WINDOW_H_FRAC);
    # la vista sul campo è tutto quello che resta a sinistra del pannello
    info = pygame.display.Info()
    if info.current_w > 0 and info.current_h > 0:
        C.VIEW_W = max(400, int(info.current_w * C.WINDOW_W_FRAC) - C.PANEL_W)
        C.VIEW_H = max(400, int(info.current_h * C.WINDOW_H_FRAC))
    screen = pygame.display.set_mode((C.VIEW_W + C.PANEL_W, C.VIEW_H))
    clock = pygame.time.Clock()
    world = tools.load_world(args.carica) if args.carica else World()
    renderer = Renderer(screen)
    from dashboard import Dashboard
    dash = Dashboard(renderer)            # DASHBOARD (TAB)
    sounds = Sounds()

    paused = False
    speed = 1          # passi di simulazione per frame
    turbo = False      # modalità veloce: niente disegno del campo
    selected = None
    running = True
    load_index = 0     # premendo L più volte si caricano salvataggi più vecchi

    while running:
        step_once = False
        shift = pygame.key.get_mods() & pygame.KMOD_SHIFT
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif dash.open and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN,
                                              pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                # con la dashboard aperta i comandi vanno a lei (SPAZIO resta la pausa)
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE:
                        paused = not paused
                    else:
                        dash.key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    dash.mouse_down(event.pos, world)
                elif event.type == pygame.MOUSEBUTTONUP:
                    dash.mouse_up()
                elif event.type == pygame.MOUSEMOTION:
                    dash.mouse_move(event.pos, world)
            elif event.type == pygame.KEYDOWN:
                k = event.key
                if k == pygame.K_TAB:
                    dash.open = True
                elif k == pygame.K_F12:
                    # FOTO DEL CAMPO: salva la finestra in esportazioni/
                    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "esportazioni")
                    os.makedirs(folder, exist_ok=True)
                    path = os.path.join(folder, f"foto_tick{world.tick}.png")
                    pygame.image.save(pygame.display.get_surface(), path)
                    renderer.toast(f"Foto salvata: esportazioni/{os.path.basename(path)}")
                elif k == pygame.K_F1 or getattr(event, "unicode", "") == "?":
                    renderer.show_help = not renderer.show_help
                elif k == pygame.K_ESCAPE:
                    running = False
                elif k == pygame.K_e:                 # zoom avanti
                    renderer.zoom_at(C.ZOOM_STEP)
                elif k == pygame.K_q:                 # zoom indietro
                    renderer.zoom_at(1 / C.ZOOM_STEP)
                elif k == pygame.K_SPACE:
                    paused = not paused
                elif k == pygame.K_n:
                    step_once = True
                elif k in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    speed = min(speed + 1, 20)
                elif k in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    speed = max(speed - 1, 1)
                elif k == pygame.K_UP:      # batteri più veloci
                    world.move_scale = min(round(world.move_scale + 0.1, 1), 3.0)
                elif k == pygame.K_DOWN:    # batteri più lenti
                    world.move_scale = max(round(world.move_scale - 0.1, 1), 0.1)
                elif k == pygame.K_r:
                    world.reset()
                    selected = None
                    renderer.center_on(C.WORLD_W / 2, C.WORLD_H / 2)
                elif k == pygame.K_c and selected is not None:
                    renderer.center_on(selected.x, selected.y)
                elif k == pygame.K_f:
                    renderer.show_food = not renderer.show_food
                elif k == pygame.K_s:
                    renderer.show_senses = not renderer.show_senses
                elif k == pygame.K_t:               # mappe dell'ambiente
                    renderer.overlay = (renderer.overlay + 1) % len(OVERLAYS)
                elif k == pygame.K_g:               # albero delle specie
                    renderer.show_tree = not renderer.show_tree
                # --- strumenti ---
                elif k == pygame.K_k:               # 1) salva
                    path = tools.save_world(world)
                    renderer.toast(f"Colonia salvata: {os.path.basename(path)}")
                    load_index = 0
                elif k == pygame.K_l:               # 1) carica (di nuovo = più vecchio)
                    saves = tools.list_saves()
                    if saves:
                        path = saves[load_index % len(saves)]
                        world = tools.load_world(path)
                        selected = None
                        renderer.toast(f"Caricato ({load_index % len(saves) + 1}/{len(saves)}): "
                                       f"{os.path.basename(path)}  tick {world.tick}")
                        load_index += 1
                    else:
                        renderer.toast("Nessun salvataggio: premi K per salvare")
                elif k == pygame.K_h:               # 2) grafici storici
                    renderer.show_graphs = not renderer.show_graphs
                elif k == pygame.K_b:               # 3) cervello del selezionato
                    renderer.show_brain = not renderer.show_brain
                    if renderer.show_brain and selected is None:
                        renderer.toast("Seleziona un batterio per vedere il suo cervello")
                elif k == pygame.K_v:               # 4) evento ambientale
                    renderer.toast(f"Evento: {world.start_event()}")
                elif pygame.K_0 <= k <= pygame.K_7:  # 5) pennelli (6-7 allevamento)
                    renderer.brush = k - pygame.K_0
                    renderer.toast(f"Pennello: {BRUSHES[renderer.brush]}")
                elif k == pygame.K_o:               # ALLEVAMENTO: salva un campione
                    if selected is not None:
                        renderer.toast(f"Campione salvato: {tools.save_champion(selected)}")
                    else:
                        renderer.toast("Seleziona prima un batterio da salvare come campione")
                elif k == pygame.K_p:               # ARENA: i campioni gareggiano
                    if renderer.arena_result is not None:
                        renderer.arena_result = None
                    else:
                        def progress(f):
                            pygame.event.pump()
                            renderer.big_text(f"ARENA IN CORSO... {f * 100:.0f}%",
                                              C.VIEW_W // 2, C.VIEW_H // 2)
                            pygame.display.flip()
                        res = tools.arena(progress=progress)
                        if res:
                            renderer.arena_result = res
                        else:
                            renderer.toast("Nessun campione: seleziona un batterio e premi O")
                elif k == pygame.K_x:               # 6) regioni isolate
                    world.toggle_regions()
                    renderer.toast("Campo diviso in 4 regioni isolate" if world.regions
                                   else "Regioni riunite")
                elif k == pygame.K_m:               # 7) modalità veloce
                    turbo = not turbo
                    renderer.toast("Modalità veloce: il campo non viene disegnato" if turbo
                                   else "Modalità normale")
                elif k == pygame.K_j:               # 8) esporta CSV
                    paths = tools.export_csv(world)
                    renderer.toast("Esportati: " + ", ".join(os.path.basename(p) for p in paths), 5)
                elif k == pygame.K_i:               # 9) segui il selezionato
                    renderer.follow = not renderer.follow and selected is not None
                    if selected is None:
                        renderer.toast("Seleziona prima un batterio")
                elif k == pygame.K_u:               # 10) suoni
                    if not sounds.ok:
                        renderer.toast("Audio non disponibile su questo computer")
                    else:
                        renderer.toast("Suoni accesi" if sounds.toggle() else "Suoni spenti")
            elif event.type == pygame.MOUSEWHEEL:
                # rotellina: zoom centrato sul punto sotto il mouse
                sx, sy = pygame.mouse.get_pos()
                if sx < C.VIEW_W and not renderer.minimap_rect.collidepoint(sx, sy):
                    renderer.zoom_at(C.ZOOM_STEP ** event.y, sx, sy)
                else:
                    renderer.zoom_at(C.ZOOM_STEP ** event.y)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button in (4, 5):
                    continue   # rotellina su sistemi vecchi: gestita da MOUSEWHEEL
                sx, sy = event.pos
                if sx >= C.VIEW_W:
                    continue
                if renderer.minimap_rect.collidepoint(sx, sy):
                    # click sulla minimappa: centra la vista su quel punto
                    if event.button == 1:
                        renderer.center_on(*renderer.minimap_to_world(sx, sy))
                    continue
                mx, my = renderer.screen_to_world(sx, sy)
                if event.button == 1 and renderer.brush == 1:
                    world.add_oasis(mx, my)           # pennello: nuova oasi
                elif event.button == 1 and renderer.brush == 3:
                    world.add_pond(mx, my)            # pennello: nuova pozza
                elif event.button == 1 and renderer.brush in (6, 7):
                    # ALLEVAMENTO: premia o punisce il batterio cliccato
                    hit = world.bacterium_at(mx, my, tolerance=12 / renderer.zoom)
                    if hit is not None:
                        if renderer.brush == 6:
                            world.reward(hit)
                            renderer.toast(f"#{hit.id} premiato: farà figli presto")
                        else:
                            world.punish(hit)
                            renderer.toast(f"#{hit.id} punito")
                        selected = hit
                elif event.button == 1 and renderer.brush == 0:
                    hit = world.bacterium_at(mx, my, tolerance=12 / renderer.zoom)
                    if hit is not None:
                        selected = hit
                    else:
                        world.add_food(mx, my)
                elif event.button == 3:
                    world.spawn(mx, my)

        # tasti tenuti premuti: A/D/W/Z spostano la vista (MAIUSC = più veloce)
        keys = pygame.key.get_pressed() if not dash.open else pygame.key.ScancodeWrapper([0] * 512)
        step = C.PAN_SPEED * (4 if shift else 1)
        dx = (keys[pygame.K_d] - keys[pygame.K_a]) * step
        dy = (keys[pygame.K_z] - keys[pygame.K_w]) * step
        if dx or dy:
            renderer.pan(dx, dy)
            renderer.follow = False
        mouse = pygame.mouse.get_pressed()
        mpos = pygame.mouse.get_pos()
        if mouse[0]:
            if renderer.minimap_rect.collidepoint(mpos):
                # trascinando sulla minimappa la vista segue il mouse
                renderer.center_on(*renderer.minimap_to_world(*mpos))
            elif mpos[0] < C.VIEW_W and renderer.brush in (2, 4, 5):
                # PENNELLI che si trascinano: muro, tossine, gomma
                mx, my = renderer.screen_to_world(*mpos)
                if renderer.brush == 2:
                    world.paint_walls(mx, my, C.BRUSH_RADIUS)
                elif renderer.brush == 4:
                    world.add_toxin(mx, my)
                else:
                    world.erase(mx, my, C.BRUSH_RADIUS)

        if not paused:
            if turbo:
                # MODALITÀ VELOCE: quanti più tick possibile in ~1/5 di secondo
                t0 = pygame.time.get_ticks()
                while pygame.time.get_ticks() - t0 < 200:
                    world.step()
            else:
                for _ in range(speed):
                    world.step()
        elif step_once:
            world.step()

        # chi viene seguito e si divide: si continua con una delle figlie
        if selected is not None and not selected.alive and selected.daughters:
            selected = selected.daughters[0]
        if renderer.follow and selected is not None and selected.alive:
            renderer.center_on(selected.x, selected.y)

        if dash.open:
            dash.draw(world)
            pygame.display.flip()
            clock.tick(C.FPS)
            continue
        if turbo:
            screen.fill((6, 7, 12), (0, 0, C.VIEW_W, C.VIEW_H))
            renderer.big_text("MODALITÀ VELOCE (M per tornare)", C.VIEW_W // 2, C.VIEW_H // 2 - 60)
            renderer.draw_graphs(world)
        else:
            renderer.draw_food(world)
            renderer.draw_bacteria(world, selected)
            if renderer.show_tree:
                renderer.draw_tree(world)
            if renderer.show_graphs:
                renderer.draw_graphs(world)
            if renderer.show_brain:
                renderer.draw_brain(selected)
            if renderer.follow:
                renderer.draw_diary(selected)
            if renderer.arena_result is not None:
                renderer.draw_arena()
        if renderer.show_help:
            renderer.draw_help()
        renderer.draw_hud(world)
        renderer.draw_minimap(world)
        renderer.draw_panel(world, selected, paused, speed, clock.get_fps(),
                            world.move_scale)
        sounds.update(world)
        pygame.display.flip()
        clock.tick(C.FPS)

    pygame.quit()


if __name__ == "__main__":
    sys.exit(main())
