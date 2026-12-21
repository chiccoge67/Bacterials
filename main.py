"""BACTERIALS - simulazione di una colonia di batteri con AI e mutazioni genetiche.

Avvio:  python main.py
"""
import pygame

import config as C
from render import Renderer, OVERLAYS
from world import World


def main():
    pygame.init()
    pygame.display.set_caption("BACTERIALS")
    screen = pygame.display.set_mode((C.VIEW_W + C.PANEL_W, C.VIEW_H))
    clock = pygame.time.Clock()
    world = World()
    renderer = Renderer(screen)

    paused = False
    speed = 1          # passi di simulazione per frame
    selected = None
    running = True

    while running:
        step_once = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_e:                 # zoom avanti
                    renderer.zoom_at(C.ZOOM_STEP)
                elif event.key == pygame.K_q:                 # zoom indietro
                    renderer.zoom_at(1 / C.ZOOM_STEP)
                elif event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_n:
                    step_once = True
                elif event.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                    speed = min(speed + 1, 20)
                elif event.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                    speed = max(speed - 1, 1)
                elif event.key == pygame.K_UP:      # batteri più veloci
                    world.move_scale = min(round(world.move_scale + 0.1, 1), 3.0)
                elif event.key == pygame.K_DOWN:    # batteri più lenti
                    world.move_scale = max(round(world.move_scale - 0.1, 1), 0.1)
                elif event.key == pygame.K_r:
                    world.reset()
                    selected = None
                    renderer.center_on(C.WORLD_W / 2, C.WORLD_H / 2)
                elif event.key == pygame.K_c and selected is not None:
                    renderer.center_on(selected.x, selected.y)
                elif event.key == pygame.K_f:
                    renderer.show_food = not renderer.show_food
                elif event.key == pygame.K_s:
                    renderer.show_senses = not renderer.show_senses
                elif event.key == pygame.K_t:               # mappe dell'ambiente
                    renderer.overlay = (renderer.overlay + 1) % len(OVERLAYS)
                elif event.key == pygame.K_g:               # albero delle specie
                    renderer.show_tree = not renderer.show_tree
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
                if event.button == 1:
                    hit = world.bacterium_at(mx, my, tolerance=12 / renderer.zoom)
                    if hit is not None:
                        selected = hit
                    else:
                        world.add_food(mx, my)
                elif event.button == 3:
                    world.spawn(mx, my)

        # tasti tenuti premuti: A/D/W/Z spostano la vista (MAIUSC = più veloce)
        keys = pygame.key.get_pressed()
        step = C.PAN_SPEED * (4 if keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT] else 1)
        dx = (keys[pygame.K_d] - keys[pygame.K_a]) * step
        dy = (keys[pygame.K_z] - keys[pygame.K_w]) * step
        if dx or dy:
            renderer.pan(dx, dy)
        # trascinando sulla minimappa la vista segue il mouse
        if pygame.mouse.get_pressed()[0]:
            mpos = pygame.mouse.get_pos()
            if renderer.minimap_rect.collidepoint(mpos):
                renderer.center_on(*renderer.minimap_to_world(*mpos))

        if not paused:
            for _ in range(speed):
                world.step()
        elif step_once:
            world.step()

        renderer.draw_food(world)
        renderer.draw_bacteria(world, selected)
        if renderer.show_tree:
            renderer.draw_tree(world)
        renderer.draw_minimap(world)
        renderer.draw_panel(world, selected, paused, speed, clock.get_fps(),
                            world.move_scale)
        pygame.display.flip()
        clock.tick(C.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
