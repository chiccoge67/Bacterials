"""Il singolo batterio: sensi, cervello, metabolismo, crescita, divisione, morte."""
import math
import random

import config as C
from genome import Genome

_next_id = 0


def _new_id():
    global _next_id
    _next_id += 1
    return _next_id


class Bacterium:
    def __init__(self, x, y, genome=None, energy=C.START_ENERGY,
                 radius=C.MIN_RADIUS, generation=0, heading=None):
        self.id = _new_id()
        self.x, self.y = x, y
        self.vx = self.vy = 0.0
        self.heading = random.uniform(0, 2 * math.pi) if heading is None else heading
        self.genome = genome or Genome()
        self.energy = energy
        self.radius = radius
        self.age = 0
        self.generation = generation
        self.cooldown = C.DIVISION_COOLDOWN // 2
        self.alive = True
        self.cause = None          # causa di morte: "fame" o "vecchiaia"
        self.neighbors = 0         # aggiornato dal mondo ad ogni tick
        self.last_turn = 0.0
        self.last_thrust = 0.0
        self.children = 0

    # --- proprietà derivate -------------------------------------------------
    @property
    def max_energy(self):
        return 20.0 + 3.0 * self.radius * self.radius

    def metabolism(self):
        g = self.genome
        speed2 = self.vx * self.vx + self.vy * self.vy
        return (C.BASE_METABOLISM * self.radius * self.radius
                + C.MOVE_COST * speed2 * self.radius
                + C.SENSE_COST * g["sense_radius"]
                + C.SPEED_TRAIT_COST * g["max_speed"]
                + C.EFFICIENCY_TRAIT_COST * g["efficiency"])

    # --- sensi --------------------------------------------------------------
    def sense(self, world):
        r = self.genome["sense_radius"]
        here = world.food_at(self.x, self.y)

        def probe(angle):
            a = self.heading + angle
            return world.food_at(self.x + math.cos(a) * r,
                                 self.y + math.sin(a) * r) - here

        return [
            here,
            probe(0.0),
            probe(-math.pi / 4),
            probe(math.pi / 4),
            min(self.energy / 100.0, 2.0),
            min(self.neighbors / 6.0, 2.0),
            self.radius / self.genome["division_size"],
            1.0,
        ]

    # --- un passo di vita ---------------------------------------------------
    def step(self, world):
        g = self.genome
        self.age += 1
        if self.cooldown > 0:
            self.cooldown -= 1

        # 1) PENSARE: il cervello decide rotazione e spinta
        turn, thrust = g.brain.think(self.sense(world))
        self.last_turn, self.last_thrust = turn, thrust

        # 2) MUOVERSI (con un po' di moto browniano)
        self.heading += turn * C.MAX_TURN + random.gauss(0, 0.05)
        speed = thrust * g["max_speed"]
        k = 1.0 - C.FRICTION
        self.vx = self.vx * C.FRICTION + math.cos(self.heading) * speed * k
        self.vy = self.vy * C.FRICTION + math.sin(self.heading) * speed * k
        self.x += self.vx
        self.y += self.vy
        self._walls()

        # 3) MANGIARE
        eaten = world.eat(self.x, self.y, C.EAT_RATE * self.radius)
        self.energy += eaten * C.FOOD_TO_ENERGY * g["efficiency"]

        # 4) CONSUMARE energia (metabolismo)
        self.energy -= self.metabolism()

        # 5) CRESCERE se c'è energia in eccesso
        if self.energy > C.GROWTH_MIN_ENERGY and self.radius < g["division_size"]:
            self.radius += C.GROWTH_RATE
            self.energy -= C.GROWTH_RATE * C.GROWTH_ENERGY_COST
        self.energy = min(self.energy, self.max_energy)

        # 6) MORIRE
        if self.energy <= 0:
            self.die("fame")
        elif self.age > g["max_age"]:
            self.die("vecchiaia")

    def _walls(self):
        r = self.radius
        if self.x < r:
            self.x, self.vx = r, abs(self.vx)
            self.heading = math.pi - self.heading
        elif self.x > C.WORLD_W - r:
            self.x, self.vx = C.WORLD_W - r, -abs(self.vx)
            self.heading = math.pi - self.heading
        if self.y < r:
            self.y, self.vy = r, abs(self.vy)
            self.heading = -self.heading
        elif self.y > C.WORLD_H - r:
            self.y, self.vy = C.WORLD_H - r, -abs(self.vy)
            self.heading = -self.heading

    def die(self, cause):
        self.alive = False
        self.cause = cause

    # --- MOLTIPLICARSI ------------------------------------------------------
    def can_divide(self):
        return (self.alive
                and self.cooldown == 0
                and self.radius >= self.genome["division_size"]
                and self.energy >= C.DIVISION_MIN_ENERGY)

    def divide(self):
        """Scissione binaria: due figlie con metà energia e metà area ciascuna.
        Ogni figlia riceve una copia del genoma che può mutare."""
        energy = (self.energy - C.DIVISION_COST) / 2.0
        radius = max(C.MIN_RADIUS, self.radius / math.sqrt(2))
        ox, oy = math.cos(self.heading) * radius, math.sin(self.heading) * radius
        daughters = []
        for sign in (1, -1):
            d = Bacterium(self.x + sign * ox, self.y + sign * oy,
                          genome=self.genome.mutated(), energy=energy,
                          radius=radius, generation=self.generation + 1,
                          heading=self.heading + (0 if sign > 0 else math.pi))
            d.cooldown = C.DIVISION_COOLDOWN
            daughters.append(d)
        self.alive = False
        self.cause = "divisione"
        return daughters
