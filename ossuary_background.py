"""Layered ossuary background used by Level 3."""

from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


DUST_COUNT = 30


class OssuaryBackground:
    """A deep brown-gray catacomb assembled from the Level 3 art."""

    def __init__(self) -> None:
        root = Path("animations") / "level 3 assets"
        self.base = self._create_gradient()
        self.wall = self._load_scaled(root / "lvl3_stone_wall.png", 2)
        self.hole = self._load_scaled(root / "lvl3_stone_wall_hole.png", 2)
        self.alcove = self._load_scaled(root / "lvl3_alcove.png", 2)
        self.pillar = self._load_scaled(root / "lvl3_pillar_bone.png", 2)

        for image, tint, alpha in (
            (self.wall, (87, 78, 75), 150),
            (self.hole, (78, 70, 70), 175),
            (self.alcove, (92, 82, 78), 135),
            (self.pillar, (82, 73, 72), 135),
        ):
            image.fill((*tint, alpha), special_flags=pygame.BLEND_RGBA_MULT)

        self.dust_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(3303)
        self.dust = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(70, SCREEN_HEIGHT - 60),
                rng.uniform(2.0, 8.0),
                rng.uniform(-4.0, 2.0),
                rng.choice((1, 1, 1, 2)),
                rng.randint(18, 48),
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
        top = (7, 6, 10)
        bottom = (29, 24, 24)
        for y in range(SCREEN_HEIGHT):
            blend = y / max(1, SCREEN_HEIGHT - 1)
            color = tuple(
                round(start + (end - start) * blend)
                for start, end in zip(top, bottom)
            )
            pygame.draw.line(surface, color, (0, y), (SCREEN_WIDTH, y))
        return surface

    def update(self, dt: float) -> None:
        for particle in self.dust:
            particle[0] += particle[2] * dt
            particle[1] += particle[3] * dt
            if particle[0] > SCREEN_WIDTH + 3:
                particle[0] = -3
            if particle[1] < 55:
                particle[1] = SCREEN_HEIGHT - 65
            elif particle[1] > SCREEN_HEIGHT - 45:
                particle[1] = 65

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
        start_x = -round((camera_x * 0.10) % tile_width) - tile_width
        start_y = 74 - round(camera_y * 0.07)
        row = 0
        for y in range(start_y, SCREEN_HEIGHT, tile_height):
            column = 0
            for x in range(start_x, SCREEN_WIDTH + tile_width, tile_width):
                image = self.hole if (row * 7 + column * 5) % 13 == 6 else self.wall
                surface.blit(image, (x, y))
                column += 1
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((3, 2, 5, 112))
        surface.blit(shade, (0, 0))

    def _draw_architecture(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        floor_y = 625 - round(camera_y * 0.10)
        for index, world_x in enumerate((820, 2580, 4470, 6350, 8240)):
            screen_x = round(world_x - camera_x * 0.18)
            image = self.alcove if index % 2 == 0 else self.pillar
            rect = image.get_rect(midbottom=(screen_x, floor_y))
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(image, rect)

    def _draw_dust(self, surface: pygame.Surface) -> None:
        self.dust_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha in self.dust:
            pygame.draw.circle(
                self.dust_layer,
                (164, 147, 132, alpha),
                (round(x), round(y)),
                size,
            )
        surface.blit(self.dust_layer, (0, 0))
