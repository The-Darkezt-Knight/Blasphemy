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

# Wall parallax (0.14) spans ~0..2417px across LEVEL_FIVE_WIDTH (9400); center is col 12 (~1200px).
# Columns 7..17 span 11 * 96 = 1056px (~1000px wide central fracture).
CRACK_START_COL = 7
CRACK_END_COL = 17

# Per-column (open_row_start, open_row_end_exclusive) for the central fracture envelope.
CRACK_OPEN_ROWS: dict[int, tuple[int, int]] = {
    7: (3, 4),
    8: (2, 5),
    9: (1, 5),
    10: (1, 6),
    11: (1, 6),
    12: (1, 6),
    13: (1, 6),
    14: (1, 6),
    15: (1, 5),
    16: (2, 5),
    17: (3, 4),
}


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


def _load_jagged_edge_tile(*, flip_x: bool) -> pygame.Surface:
    """Place the 2-brick jagged edge (_04) at matching brick scale inside a 96x98 cell."""
    cropped = _trim_inset(pygame.image.load(_asset_path(4)).convert_alpha(), inset=3)
    edge_width = round(WALL_CELL[0] * cropped.get_width() / 256)
    edge = pygame.transform.smoothscale(cropped, (edge_width, WALL_CELL[1]))
    if flip_x:
        edge = pygame.transform.flip(edge, True, False)
    cell = pygame.Surface(WALL_CELL, pygame.SRCALPHA)
    dest_x = WALL_CELL[0] - edge_width if flip_x else 0
    cell.blit(edge, (dest_x, 0))
    cell.fill(WALL_TINT, special_flags=pygame.BLEND_RGBA_MULT)
    return cell


def _load_top_fringe_tile(number: int) -> pygame.Surface:
    """Create a hanging jagged stone lip inside a 96x98 cell for the upper crack rim."""
    cropped = _trim_inset(pygame.image.load(_asset_path(number)).convert_alpha(), inset=3)
    height = min(WALL_CELL[1], round(WALL_CELL[0] * cropped.get_height() / cropped.get_width()))
    scaled = pygame.transform.smoothscale(cropped, (WALL_CELL[0], height))
    cell = pygame.Surface(WALL_CELL, pygame.SRCALPHA)
    cell.blit(scaled, (0, 0))
    cell.fill(WALL_TINT, special_flags=pygame.BLEND_RGBA_MULT)
    return cell


def _load_trimmed_prop(
    number: int, size: tuple[int, int], tint: tuple[int, int, int, int] = CEILING_TINT
) -> pygame.Surface:
    cropped = _trim_inset(pygame.image.load(_asset_path(number)).convert_alpha(), inset=3)
    scaled = pygame.transform.smoothscale(cropped, size)
    scaled.fill(tint, special_flags=pygame.BLEND_RGBA_MULT)
    return scaled


class CatacombBackground:
    """Catacomb masonry walls split by a wide natural central crack exposing the cavern."""

    def __init__(self) -> None:
        source = pygame.image.load(ASSET_ROOT / "level_5_background.jpg").convert()
        target_width = round(SCREEN_WIDTH * 1.24)
        scale = target_width / source.get_width()
        self.backdrop = pygame.transform.smoothscale(
            source,
            (target_width, round(source.get_height() * scale)),
        )

        # Solid bricks: 0=clean, 1=blood-flecked, 2=cracked web, 3=deep fissure pit
        self.wall_tiles = [
            _load_wall_tile(number, solid=True) for number in (1, 2, 3, 10)
        ]
        self.breach_holes = [
            _load_wall_tile(8, solid=False),
            _load_wall_tile(9, solid=False),
        ]
        self.left_jagged_edge = _load_jagged_edge_tile(flip_x=False)
        self.right_jagged_edge = _load_jagged_edge_tile(flip_x=True)
        self.top_left_corner = _load_trimmed_prop(14, WALL_CELL, WALL_TINT)
        self.top_right_corner = _load_trimmed_prop(15, WALL_CELL, WALL_TINT)
        self.top_rim_overhangs = [
            _load_top_fringe_tile(16),
            _load_top_fringe_tile(17),
        ]
        self.bottom_rim_ruins = [
            _load_trimmed_prop(25, (WALL_CELL[0], 42), WALL_TINT),
            _load_trimmed_prop(26, (WALL_CELL[0], 42), WALL_TINT),
        ]
        self.bottom_left_step = pygame.transform.flip(
            self.bottom_rim_ruins[1], True, False
        )
        self.bottom_right_step = self.bottom_rim_ruins[1]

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

    def _select_wall_tile(
        self, column: int, row: int, value: int
    ) -> tuple[pygame.Surface | None, int]:
        """Return (surface, y_offset) for a wall grid cell, leaving the central crack open."""
        open_span = CRACK_OPEN_ROWS.get(column)
        if open_span is not None:
            open_start, open_end = open_span
            # Tapering tips at the far left and right ends use breached hole tiles.
            if column in (CRACK_START_COL, CRACK_END_COL):
                if open_start <= row < open_end:
                    return self.breach_holes[column % len(self.breach_holes)], 0
                if row in (open_start - 1, open_end):
                    return self.wall_tiles[2 if (value % 2 == 0) else 3], 0

            # Outer transition slopes (cols 8, 9, 15, 16) blend solid wall into open chasm.
            elif column in (8, 16):
                if row == 2:
                    return (
                        self.top_left_corner if column == 8 else self.top_right_corner,
                        0,
                    )
                if row == 3:
                    return (
                        self.left_jagged_edge if column == 8 else self.right_jagged_edge,
                        0,
                    )
                if row == 4:
                    return self.breach_holes[(column + row) % len(self.breach_holes)], 0
                if row in (open_start - 1, open_end):
                    return self.wall_tiles[2], 0

            elif column in (9, 15):
                if row == 0:
                    return self.top_rim_overhangs[column % len(self.top_rim_overhangs)], 0
                if row == open_start:
                    return (
                        self.top_left_corner if column == 9 else self.top_right_corner,
                        0,
                    )
                if open_start < row < open_end - 1:
                    return None, 0
                if row == open_end - 1:
                    return (
                        self.bottom_left_step if column == 9 else self.bottom_right_step,
                        WALL_CELL[1] - 42,
                    )
                if row == open_end:
                    return self.wall_tiles[2 if (value % 3) else 3], 0

            # Wide central cavern breach (cols 10..14): open cavern framed by jagged top/bottom lips.
            else:
                if row == open_start - 1:
                    return self.top_rim_overhangs[column % len(self.top_rim_overhangs)], 0
                if open_start <= row < open_end - 1:
                    return None, 0
                if row == open_end - 1:
                    return (
                        self.bottom_rim_ruins[column % len(self.bottom_rim_ruins)],
                        WALL_CELL[1] - 42,
                    )

        # Stress cracks around columns 5..6 and 18..19 tapering outward from the main chasm.
        if column in (5, 6, 18, 19) and 2 <= row <= 4 and value % 3 != 0:
            return self.wall_tiles[2 if (column + row) % 2 == 0 else 3], 0

        if value % 18 == 0:
            return self.wall_tiles[2], 0
        if value % 10 < 7:
            return self.wall_tiles[0], 0
        return self.wall_tiles[1], 0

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
                image, offset_y = self._select_wall_tile(column, row, value)
                if image is not None:
                    surface.blit(image, (x, y + offset_y))
                x += tile_width
                column += 1
            y += tile_height
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 4, 6, 28))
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
