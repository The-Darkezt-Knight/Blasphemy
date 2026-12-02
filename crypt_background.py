"""Layered crypt background used by the Level 2 preview."""

from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


DUST_COUNT = 24


class CryptBackground:
    """A restrained parallax interior assembled from the available crypt art."""

    def __init__(self) -> None:
        root = Path("animations") / "level 2 assets"
        self.base = self._create_gradient()
        self.wall = self._load_scaled(root / "lvl2_stone_wall.png", 2)
        self.broken_wall = self._load_scaled(
            root / "lvl2_stone_wall_broken.png", 2
        )
        self.pillar = self._load_scaled(root / "lvl2_pillar_tomb.png", 2)
        self.relief = self._load_scaled(root / "lvl2_wall_relief_arch.png", 2)

        for image, tint, alpha in (
            (self.wall, (80, 77, 111), 145),
            (self.broken_wall, (76, 72, 105), 155),
            (self.pillar, (72, 70, 99), 175),
            (self.relief, (76, 76, 112), 155),
        ):
            image.fill((*tint, alpha), special_flags=pygame.BLEND_RGBA_MULT)

        self.elapsed = 0.0
        self.dust_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(2202)
        self.dust = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(80, SCREEN_HEIGHT - 80),
                rng.uniform(2.0, 7.0),
                rng.uniform(-3.0, 3.0),
                rng.choice((1, 1, 2)),
                rng.randint(22, 58),
            ]
            for _ in range(DUST_COUNT)
        ]

    @staticmethod
    def _load_scaled(path: Path, scale: int) -> pygame.Surface:
        image = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(
            image, (image.get_width() * scale, image.get_height() * scale)
        )

    @staticmethod
    def _create_gradient() -> pygame.Surface:
        surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        top = (8, 7, 15)
        bottom = (25, 22, 39)
        for y in range(SCREEN_HEIGHT):
            blend = y / max(1, SCREEN_HEIGHT - 1)
            color = tuple(
                round(start + (end - start) * blend)
                for start, end in zip(top, bottom)
            )
            pygame.draw.line(surface, color, (0, y), (SCREEN_WIDTH, y))
        return surface

    def update(self, dt: float) -> None:
        self.elapsed += dt
        for particle in self.dust:
            particle[0] += particle[2] * dt
            particle[1] += particle[3] * dt
            if particle[0] > SCREEN_WIDTH + 4:
                particle[0] = -4
            if particle[1] < 70:
                particle[1] = SCREEN_HEIGHT - 70
            elif particle[1] > SCREEN_HEIGHT - 60:
                particle[1] = 80

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        surface.blit(self.base, (0, 0))
        self._draw_wall_field(surface, camera_x, camera_y)
        self._draw_architecture(surface, camera_x, camera_y)
        self._draw_dust(surface)

    def _draw_wall_field(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width = self.wall.get_width()
        tile_height = self.wall.get_height()
        start_x = -round((camera_x * 0.12) % tile_width) - tile_width
        start_y = 105 - round(camera_y * 0.08)
        row = 0
        for y in range(start_y, SCREEN_HEIGHT, tile_height):
            column = 0
            for x in range(start_x, SCREEN_WIDTH + tile_width, tile_width):
                image = (
                    self.broken_wall
                    if (row * 5 + column * 3) % 11 == 4
                    else self.wall
                )
                surface.blit(image, (x, y))
                column += 1
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((3, 3, 9, 92))
        surface.blit(shade, (0, 0))

    def _draw_architecture(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for world_x in (380, 1650, 2920, 4210, 5480, 6760, 8040, 9250):
            screen_x = round(world_x - camera_x * 0.28)
            if -self.pillar.get_width() < screen_x < SCREEN_WIDTH:
                rect = self.pillar.get_rect(
                    midbottom=(screen_x, 675 - round(camera_y * 0.16))
                )
                surface.blit(self.pillar, rect)

        for world_x in (980, 3560, 6120, 8700):
            screen_x = round(world_x - camera_x * 0.20)
            if -self.relief.get_width() < screen_x < SCREEN_WIDTH:
                rect = self.relief.get_rect(
                    midbottom=(screen_x, 565 - round(camera_y * 0.12))
                )
                surface.blit(self.relief, rect)

    def _draw_dust(self, surface: pygame.Surface) -> None:
        self.dust_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha in self.dust:
            pygame.draw.circle(
                self.dust_layer,
                (157, 151, 188, alpha),
                (round(x), round(y)),
                size,
            )
        surface.blit(self.dust_layer, (0, 0))
