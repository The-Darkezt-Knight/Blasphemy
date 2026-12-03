"""Layered blood-cavern catacomb background used by Level 5."""

from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


EMBER_COUNT = 28
ASSET_ROOT = Path("animations") / "new assets" / "level 5 assets"
WALL_CELL = (96, 98)
WALL_TINT = (170, 154, 160, 255)
CEILING_TINT = (176, 160, 166, 255)


def _asset_path(number: int) -> Path:
    return ASSET_ROOT / f"level_5_assets-Photoroom_{number:02d}.png"


def _trim_inset(image: pygame.Surface, inset: int = 3) -> pygame.Surface:
    width = max(1, image.get_width() - inset * 2)
    height = max(1, image.get_height() - inset * 2)
    return image.subsurface(pygame.Rect(inset, inset, width, height)).copy()


def _load_wall_tile(number: int, *, solid: bool) -> pygame.Surface:
    cropped = _trim_inset(pygame.image.load(_asset_path(number)).convert_alpha(), inset=3)
    if solid:
        surface = pygame.Surface(cropped.get_size())
        surface.fill((10, 6, 8))
        surface.blit(cropped, (0, 0))
        scaled = pygame.transform.smoothscale(surface, WALL_CELL).convert()
    else:
        scaled = pygame.transform.smoothscale(cropped, WALL_CELL)
    scaled.fill(WALL_TINT, special_flags=pygame.BLEND_RGBA_MULT)
    return scaled


def _load_trimmed_prop(
    number: int, size: tuple[int, int], tint: tuple[int, int, int, int] = CEILING_TINT
) -> pygame.Surface:
    cropped = _trim_inset(pygame.image.load(_asset_path(number)).convert_alpha(), inset=3)
    scaled = pygame.transform.smoothscale(cropped, size)
    scaled.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
    return scaled


class CatacombBackground:
    """Catacomb masonry walls with breached openings exposing the crimson cavern backdrop."""

    def __init__(self) -> None:
        source = pygame.image.load(ASSET_ROOT / "level_5_background.jpg").convert()
        target_width = round(SCREEN_WIDTH * 1.24)
        scale = target_width / source.get_width()
        self.backdrop = pygame.transform.smoothscale(
            source,
            (target_width, round(source.get_height() * scale)),
        )

        self.wall_tiles = [
            _load_wall_tile(number, solid=True) for number in (1, 2, 3, 10)
        ]
        self.opening_tiles = [
            _load_wall_tile(8, solid=False),
            _load_wall_tile(9, solid=False),
        ]
        self.ceiling_tiles = [
            _load_trimmed_prop(11, (96, 40)),
            _load_trimmed_prop(12, (96, 40)),
            _load_trimmed_prop(13, (96, 46)),
        ]
        self.ceiling_overhangs = [
            _load_trimmed_prop(16, (96, 92)),
            _load_trimmed_prop(17, (96, 78)),
            _load_trimmed_prop(18, (96, 112)),
        ]

        self.ember_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(5505)
        self.embers = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(80, SCREEN_HEIGHT - 45),
                rng.uniform(-4.0, 5.0),
                rng.uniform(-12.0, -3.5),
                rng.choice((1, 1, 2)),
                rng.randint(24, 66),
            ]
            for _ in range(EMBER_COUNT)
        ]

    def update(self, dt: float) -> None:
        for ember in self.embers:
            ember[0] += ember[2] * dt
            ember[1] += ember[3] * dt
            if ember[1] < 65:
                ember[0] = (ember[0] + 197) % SCREEN_WIDTH
                ember[1] = SCREEN_HEIGHT - 35
            if ember[0] < -3:
                ember[0] = SCREEN_WIDTH + 3
            elif ember[0] > SCREEN_WIDTH + 3:
                ember[0] = -3

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        self._draw_backdrop(surface, camera_x, camera_y)
        self._draw_wall_field(surface, camera_x, camera_y)
        self._draw_ceiling(surface, camera_x, camera_y)
        self._draw_embers(surface)

    def _draw_backdrop(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        horizontal_travel = max(0, self.backdrop.get_width() - SCREEN_WIDTH)
        vertical_travel = max(0, self.backdrop.get_height() - SCREEN_HEIGHT)
        x = -min(horizontal_travel, round(camera_x * 0.032))
        y = max(
            -vertical_travel,
            min(0, -round(vertical_travel * 0.56) - round(camera_y * 0.035)),
        )
        surface.fill((10, 4, 6))
        surface.blit(self.backdrop, (x, y))

    def _draw_wall_field(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width, tile_height = WALL_CELL
        parallax_x = round(camera_x * 0.14)
        parallax_y = round(camera_y * 0.08)
        first_column = parallax_x // tile_width - 1
        first_row = parallax_y // tile_height - 1
        start_x = -(parallax_x % tile_width) - tile_width
        start_y = -(parallax_y % tile_height) - tile_height

        row = first_row
        y = start_y
        while y < SCREEN_HEIGHT:
            column = first_column
            x = start_x
            while x < SCREEN_WIDTH:
                value = (column * 37 + row * 19 + 5505) & 0x7FFFFFFF
                if row > 0 and value % 13 == 4:
                    image = self.opening_tiles[(value // 13) % len(self.opening_tiles)]
                else:
                    if value % 12 == 0:
                        variant = 3
                    elif value % 10 < 6:
                        variant = 0
                    else:
                        variant = 1 + value % 2
                    image = self.wall_tiles[variant]
                surface.blit(image, (x, y))
                x += tile_width
                column += 1
            y += tile_height
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 4, 6, 30))
        surface.blit(shade, (0, 0))

    def _draw_ceiling(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width = WALL_CELL[0]
        parallax_x = round(camera_x * 0.16)
        first_column = parallax_x // tile_width - 1
        start_x = -(parallax_x % tile_width) - tile_width
        ceiling_y = -10 - round(camera_y * 0.10)

        x = start_x
        column = first_column
        while x < SCREEN_WIDTH:
            hash_val = (column * 31 + 19) & 0x7FFFFFFF
            tile = self.ceiling_tiles[hash_val % len(self.ceiling_tiles)]
            surface.blit(tile, (x, ceiling_y))
            if hash_val % 5 == 2:
                overhang = self.ceiling_overhangs[hash_val % len(self.ceiling_overhangs)]
                surface.blit(overhang, (x, ceiling_y + 12))
            x += tile_width
            column += 1

    def _draw_embers(self, surface: pygame.Surface) -> None:
        self.ember_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha in self.embers:
            pygame.draw.circle(
                self.ember_layer,
                (236, 118, 56, alpha),
                (round(x), round(y)),
                size,
            )
        surface.blit(self.ember_layer, (0, 0))
