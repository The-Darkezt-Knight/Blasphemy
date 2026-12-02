"""Layered heretic cathedral background used by Level 4."""

from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


EMBER_COUNT = 26


class CathedralBackground:
    """A shadowed cathedral interior with red stained-glass depth."""

    def __init__(self) -> None:
        root = Path("animations") / "level 4 assets"
        self.base = self._create_gradient()
        self.wall = self._load_scaled(root / "lvl4_wall_panel.png", 2)
        self.wainscot = self._load_scaled(root / "lvl4_wall_wainscot.png", 2)
        self.window = self._load_scaled(root / "lvl4_window_pointed.png", 2)
        self.broken_window = self._load_scaled(
            root / "lvl4_window_broken.png", 2
        )
        self.pillar = self._load_scaled(root / "lvl4_pillar.png", 2)

        for image, tint, alpha in (
            (self.wall, (42, 54, 55), 165),
            (self.wainscot, (45, 59, 58), 150),
            (self.window, (116, 48, 54), 165),
            (self.broken_window, (93, 42, 49), 160),
            (self.pillar, (42, 57, 54), 145),
        ):
            image.fill((*tint, alpha), special_flags=pygame.BLEND_RGBA_MULT)

        self.ember_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(4404)
        self.embers = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(90, SCREEN_HEIGHT - 55),
                rng.uniform(-3.0, 4.0),
                rng.uniform(-11.0, -3.0),
                rng.choice((1, 1, 2)),
                rng.randint(20, 58),
            ]
            for _ in range(EMBER_COUNT)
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
        top = (5, 7, 9)
        bottom = (20, 27, 27)
        for y in range(SCREEN_HEIGHT):
            blend = y / max(1, SCREEN_HEIGHT - 1)
            color = tuple(
                round(start + (end - start) * blend)
                for start, end in zip(top, bottom)
            )
            pygame.draw.line(surface, color, (0, y), (SCREEN_WIDTH, y))
        return surface

    def update(self, dt: float) -> None:
        for ember in self.embers:
            ember[0] += ember[2] * dt
            ember[1] += ember[3] * dt
            if ember[1] < 70:
                ember[0] = (ember[0] + 173) % SCREEN_WIDTH
                ember[1] = SCREEN_HEIGHT - 45
            if ember[0] < -3:
                ember[0] = SCREEN_WIDTH + 3
            elif ember[0] > SCREEN_WIDTH + 3:
                ember[0] = -3

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        surface.blit(self.base, (0, 0))
        self._draw_wall_field(surface, camera_x, camera_y)
        self._draw_windows(surface, camera_x, camera_y)
        self._draw_embers(surface)

    def _draw_wall_field(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width = self.wall.get_width()
        tile_height = self.wall.get_height()
        start_x = -round((camera_x * 0.09) % tile_width) - tile_width
        start_y = 64 - round(camera_y * 0.07)
        for y in range(start_y, SCREEN_HEIGHT, tile_height):
            for x in range(start_x, SCREEN_WIDTH + tile_width, tile_width):
                surface.blit(self.wall, (x, y))

        trim_y = 500 - round(camera_y * 0.08)
        x = -round((camera_x * 0.12) % self.wainscot.get_width())
        while x < SCREEN_WIDTH:
            surface.blit(self.wainscot, (x, trim_y))
            x += self.wainscot.get_width()

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((1, 3, 4, 105))
        surface.blit(shade, (0, 0))

    def _draw_windows(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        floor_y = 560 - round(camera_y * 0.10)
        for index, world_x in enumerate((660, 2180, 3820, 5480, 7100, 8660)):
            screen_x = round(world_x - camera_x * 0.17)
            image = self.broken_window if index in (1, 4) else self.window
            rect = image.get_rect(midbottom=(screen_x, floor_y))
            if rect.right < 0 or rect.left > SCREEN_WIDTH:
                continue
            glow = pygame.Surface((220, 290), pygame.SRCALPHA)
            pygame.draw.ellipse(glow, (122, 27, 38, 24), glow.get_rect())
            surface.blit(glow, glow.get_rect(center=rect.center))
            surface.blit(image, rect)

            if index % 2 == 0:
                pillar_rect = self.pillar.get_rect(
                    midbottom=(screen_x + 150, floor_y + 45)
                )
                surface.blit(self.pillar, pillar_rect)

    def _draw_embers(self, surface: pygame.Surface) -> None:
        self.ember_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha in self.embers:
            pygame.draw.circle(
                self.ember_layer,
                (212, 88, 58, alpha),
                (round(x), round(y)),
                size,
            )
        surface.blit(self.ember_layer, (0, 0))
