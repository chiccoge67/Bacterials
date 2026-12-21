"""BACTERIALS - simulazione di una colonia di batteri con AI e mutazioni genetiche.

Avvio:  python main.py
"""
import pygame

import config as C
from render import Renderer
from world import World


def main():
    pygame.init()
    pygame.display.set_caption("BACTERIALS")
    screen = pygame.display.set_mode((C.WORLD_W + C.PANEL_W, C.WORLD_H))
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
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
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
                elif event.key == pygame.K_f:
                    renderer.show_food = not renderer.show_food
                elif event.key == pygame.K_s:
                    renderer.show_senses = not renderer.show_senses
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mx, my = event.pos
                if mx >= C.WORLD_W:
                    continue
                if event.button == 1:
                    hit = world.bacterium_at(mx, my)
                    if hit is not None:
                        selected = hit
                    else:
                        world.add_food(mx, my)
                elif event.button == 3:
                    world.spawn(mx, my)

        if not paused:
            for _ in range(speed):
                world.step()
        elif step_once:
            world.step()

        renderer.draw_food(world)
        renderer.draw_bacteria(world, selected)
        renderer.draw_panel(world, selected, paused, speed, clock.get_fps(),
                            world.move_scale)
        pygame.display.flip()
        clock.tick(C.FPS)

    pygame.quit()


if __name__ == "__main__":
    main()
