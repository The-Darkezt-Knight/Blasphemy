"""Animated parallax background for the ruined-village level."""

import math
from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


ASH_COUNT = 38
CLOUD_DRIFT_SPEED = 7.0
CLOUD_WRAP_WIDTH = 8200


class RuinedVillageBackground:
    def __init__(self) -> None:
        root = Path("animations") / "level 1 assets"
        self.sky = pygame.transform.scale(
            pygame.image.load(root / "lvl1_sky.png").convert(),
            (SCREEN_WIDTH, SCREEN_HEIGHT),
        )
        self.mountains = self._load_scaled(root / "lvl1_mountains.png", 3)
        self.far_ruins = pygame.image.load(
            root / "lvl1_background_assets_small.png"
        ).convert_alpha()
        self.near_ruins = pygame.image.load(
            root / "lvl1_background_assets_big.png"
        ).convert_alpha()
        self.cloud = self._load_scaled(root / "lvl1_cloud.png", 3)
        self.cloud_positions = (
            (300, 85),
            (1850, 150),
            (3700, 70),
            (5700, 125),
            (7450, 95),
        )

        self.elapsed = 0.0
        self.ash_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(1701)
        self.ash_particles = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(0, SCREEN_HEIGHT),
                rng.uniform(-7.0, 5.0),
                rng.uniform(9.0, 21.0),
                rng.choice((1, 1, 1, 2)),
                rng.randint(45, 105),
                rng.uniform(0.0, math.tau),
            ]
            for _ in range(ASH_COUNT)
        ]

    @staticmethod
    def _load_scaled(path: Path, scale: int) -> pygame.Surface:
        image = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(
            image, (image.get_width() * scale, image.get_height() * scale)
        )

    def update(self, dt: float) -> None:
        """Advance ambient motion independently from player movement."""
        self.elapsed += dt
        for particle in self.ash_particles:
            particle[0] += (
                particle[2] + math.sin(self.elapsed * 0.7 + particle[6]) * 3.0
            ) * dt
            particle[1] += particle[3] * dt

            if particle[1] > SCREEN_HEIGHT + 6:
                particle[1] = -6
                particle[0] = (particle[0] * 1.73 + 97) % SCREEN_WIDTH
            elif particle[0] < -6:
                particle[0] += SCREEN_WIDTH + 12
            elif particle[0] > SCREEN_WIDTH + 6:
                particle[0] -= SCREEN_WIDTH + 12

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        surface.blit(self.sky, (0, 0))
        self._draw_wrapped(surface, self.mountains, camera_x, camera_y, 0.10, 0.16, 670)
        self._draw_clouds(surface, camera_x, camera_y)
        self._draw_wrapped(surface, self.far_ruins, camera_x, camera_y, 0.25, 0.30, 650)
        self._draw_wrapped(surface, self.near_ruins, camera_x, camera_y, 0.50, 0.58, 650)
        self._draw_ash(surface)

    @staticmethod
    def _draw_wrapped(
        surface: pygame.Surface,
        image: pygame.Surface,
        camera_x: int,
        camera_y: int,
        horizontal_factor: float,
        vertical_factor: float,
        bottom: int,
    ) -> None:
        width = image.get_width()
        start_x = -round((camera_x * horizontal_factor) % width)
        y = bottom - image.get_height() - round(camera_y * vertical_factor)
        for x in range(start_x - width, SCREEN_WIDTH + width, width):
            surface.blit(image, (x, y))

    def _draw_clouds(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        drift = self.elapsed * CLOUD_DRIFT_SPEED
        for world_x, y in self.cloud_positions:
            screen_x = (
                round((world_x + drift - camera_x * 0.18) % CLOUD_WRAP_WIDTH) - 600
            )
            if -self.cloud.get_width() < screen_x < SCREEN_WIDTH:
                surface.blit(self.cloud, (screen_x, y - round(camera_y * 0.08)))

    def _draw_ash(self, surface: pygame.Surface) -> None:
        self.ash_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha, phase in self.ash_particles:
            flutter_x = math.sin(self.elapsed * 1.1 + phase) * 2.0
            pygame.draw.circle(
                self.ash_layer,
                (187, 193, 177, alpha),
                (round(x + flutter_x), round(y)),
                size,
            )
        surface.blit(self.ash_layer, (0, 0))

