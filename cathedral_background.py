"""Layered heretic cathedral background used by Level 4."""

from pathlib import Path
import random

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


EMBER_COUNT = 26
ASSET_ROOT = Path("animations") / "new assets" / "level 4 assets"
WALL_CELL = (128, 120)
WALL_TINT = (144, 138, 154, 255)
CEILING_TINT = (152, 146, 162, 255)


def _asset_path(number: int) -> Path:
    return ASSET_ROOT / f"level_4_assets-Photoroom_{number:02d}.png"


def _trim_inset(image: pygame.Surface, inset: int = 4) -> pygame.Surface:
    width = max(1, image.get_width() - inset * 2)
    height = max(1, image.get_height() - inset * 2)
    return image.subsurface(pygame.Rect(inset, inset, width, height)).copy()


def _load_wall_tile(number: int, *, solid: bool) -> pygame.Surface:
    raw = pygame.image.load(_asset_path(number)).convert_alpha()
    cropped = _trim_inset(raw, inset=4)
    if solid:
        surface = pygame.Surface(cropped.get_size())
        surface.fill((12, 11, 16))
        surface.blit(cropped, (0, 0))
        scaled = pygame.transform.smoothscale(surface, WALL_CELL).convert()
    else:
        scaled = pygame.transform.smoothscale(cropped, WALL_CELL)
    scaled.fill(WALL_TINT, special_flags=pygame.BLEND_RGBA_MULT)
    return scaled


def _load_trimmed_prop(
    number: int, size: tuple[int, int], tint: tuple[int, int, int, int] = CEILING_TINT
) -> pygame.Surface:
    raw = pygame.image.load(_asset_path(number)).convert_alpha()
    cropped = _trim_inset(raw, inset=4)
    scaled = pygame.transform.smoothscale(cropped, size)
    scaled.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
    return scaled


class CathedralBackground:
    """Cathedral masonry walls with gothic openings exposing the deep sanctuary backdrop."""

    def __init__(self) -> None:
        source = pygame.image.load(ASSET_ROOT / "level_4_background.jpg").convert()
        target_width = round(SCREEN_WIDTH * 1.24)
        scale = target_width / source.get_width()
        self.backdrop = pygame.transform.smoothscale(
            source,
            (target_width, round(source.get_height() * scale)),
        )

        self.wall_tiles = [
            _load_wall_tile(number, solid=True) for number in (1, 2, 3, 5)
        ]
        self.opening_tiles = [
            _load_wall_tile(number, solid=False) for number in (4, 6, 7, 8)
        ]
        self.stained_windows = [
            _load_trimmed_prop(number, WALL_CELL, (165, 145, 160, 255))
            for number in (21, 22)
        ]
        self.frieze_tiles = [
            _load_trimmed_prop(number, (192, 62), (132, 122, 138, 255))
            for number in (20, 24)
        ]
        self.ceiling_tiles = [
            _load_trimmed_prop(10, (128, 60)),
            _load_trimmed_prop(11, (128, 90)),
            _load_trimmed_prop(12, (128, 90)),
            _load_trimmed_prop(13, (128, 90)),
        ]
        self.ceiling_overhangs = [
            _load_trimmed_prop(14, (128, 64)),
            _load_trimmed_prop(15, (128, 98)),
        ]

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
        self._draw_backdrop(surface, camera_x, camera_y)
        self._draw_wall_field(surface, camera_x, camera_y)
        self._draw_frieze(surface, camera_x, camera_y)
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
            min(0, -round(vertical_travel * 0.58) - round(camera_y * 0.035)),
        )
        surface.fill((7, 8, 12))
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
                value = (column * 37 + row * 19 + 4404) & 0x7FFFFFFF
                if row in (1, 2) and column % 4 == 2:
                    # Rhythmic arched window bays & breaches let the deep cathedral show through.
                    if (column // 4 + row) % 3 == 0:
                        image = self.stained_windows[(column + row) % len(self.stained_windows)]
                    else:
                        image = self.opening_tiles[(value // 7) % len(self.opening_tiles)]
                elif row > 0 and value % 11 == 3:
                    image = self.opening_tiles[(value // 11) % len(self.opening_tiles)]
                else:
                    variant = 0 if value % 10 < 5 else 1 + value % 3
                    image = self.wall_tiles[variant]
                surface.blit(image, (x, y))
                x += tile_width
                column += 1
            y += tile_height
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((6, 5, 10, 48))
        surface.blit(shade, (0, 0))

    def _draw_frieze(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width = self.frieze_tiles[0].get_width()
        parallax_x = round(camera_x * 0.14)
        first_column = parallax_x // tile_width - 1
        start_x = -(parallax_x % tile_width) - tile_width
        frieze_y = 445 - round(camera_y * 0.08)

        x = start_x
        column = first_column
        while x < SCREEN_WIDTH:
            tile = self.frieze_tiles[column % len(self.frieze_tiles)]
            surface.blit(tile, (x, frieze_y))
            x += tile_width
            column += 1

    def _draw_ceiling(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width = self.ceiling_tiles[0].get_width()
        parallax_x = round(camera_x * 0.16)
        first_column = parallax_x // tile_width - 1
        start_x = -(parallax_x % tile_width) - tile_width
        ceiling_y = -18 - round(camera_y * 0.10)

        x = start_x
        column = first_column
        while x < SCREEN_WIDTH:
            hash_val = (column * 29 + 17) & 0x7FFFFFFF
            tile = self.ceiling_tiles[hash_val % len(self.ceiling_tiles)]
            surface.blit(tile, (x, ceiling_y))
            if hash_val % 5 == 1:
                overhang = self.ceiling_overhangs[hash_val % len(self.ceiling_overhangs)]
                surface.blit(overhang, (x, ceiling_y + 18))
            x += tile_width
            column += 1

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
