"""Shared Level 2/3 environment rendering from the new ossuary asset set."""

from pathlib import Path
import random

import pygame

from settings import PLAYER_HEIGHT, SCREEN_HEIGHT, SCREEN_WIDTH


ASSET_ROOT = (
    Path("animations") / "new assets" / "level 2 and 3 assets"
)
GROUND_TILE_SIZE = 64
WALL_CELL = (GROUND_TILE_SIZE, GROUND_TILE_SIZE)
WALL_OVERLAP = 0
WALL_STEP = (GROUND_TILE_SIZE, GROUND_TILE_SIZE)
TRAP_HEIGHT = max(12, PLAYER_HEIGHT // 4)
TRAP_WIDTH = 12
BACKGROUND_WALL_CELL = (122, 130)
BACKGROUND_WALL_OVERLAP = 10
BACKGROUND_WALL_STEP = (
    BACKGROUND_WALL_CELL[0] - BACKGROUND_WALL_OVERLAP,
    BACKGROUND_WALL_CELL[1] - BACKGROUND_WALL_OVERLAP,
)
DUST_COUNT = 26
STRUCTURE_TINT = (154, 164, 169, 255)
PLATFORM_WIDTHS = {
    144: 64,
    192: 64,
    240: 112,
    288: 160,
}
PLATFORM_CLEARANCE = 18


def _asset_path(number: int) -> Path:
    return ASSET_ROOT / f"level_3_assets-Photoroom_{number:02d}.png"


def _solidify(image: pygame.Surface) -> pygame.Surface:
    """Flatten visible pixels onto dungeon shadow while preserving cutouts."""
    mask = pygame.mask.from_surface(image, threshold=8)
    solid = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    solid.fill((14, 20, 24, 255))
    solid.blit(image, (0, 0))
    alpha_mask = mask.to_surface(
        setcolor=(255, 255, 255, 255),
        unsetcolor=(255, 255, 255, 0),
    )
    solid.blit(alpha_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return solid


def _load(number: int) -> pygame.Surface:
    image = pygame.image.load(_asset_path(number)).convert_alpha()
    return _solidify(image)


def _fit(image: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    if image.get_size() == size:
        return image.copy()
    return pygame.transform.scale(image, size)


def _fit_background_tile(image: pygame.Surface) -> pygame.Surface:
    """Remove the generated sheet's dark outer frame before tiling."""
    inset = 5
    source = image.subsurface(
        pygame.Rect(
            inset,
            inset,
            image.get_width() - inset * 2,
            image.get_height() - inset * 2,
        )
    ).copy()
    return _fit(source, BACKGROUND_WALL_CELL)


def _clean_solid_brick_tile(number: int, size: int = GROUND_TILE_SIZE) -> pygame.Surface:
    """Crop outer halo and composite brick artwork onto dark opaque mortar."""
    raw = pygame.image.load(_asset_path(number)).convert_alpha()
    inset = 5
    cropped = raw.subsurface(
        pygame.Rect(
            inset,
            inset,
            raw.get_width() - inset * 2,
            raw.get_height() - inset * 2,
        )
    )
    solid = pygame.Surface(cropped.get_size())
    solid.fill((14, 20, 24))
    solid.blit(cropped, (0, 0))
    return pygame.transform.smoothscale(solid, (size, size)).convert()


def _build_ground_cap_tile(
    base_tile: pygame.Surface,
    cap_number: int,
    size: int = GROUND_TILE_SIZE,
) -> pygame.Surface:
    """Place a clean horizontal stone floor cap flush at the top of a 64x64 brick tile."""
    raw = pygame.image.load(_asset_path(cap_number)).convert_alpha()
    cap_source = raw.subsurface(
        pygame.Rect(4, 2, raw.get_width() - 8, 18)
    )
    solid_cap = pygame.Surface(cap_source.get_size())
    solid_cap.fill((14, 20, 24))
    solid_cap.blit(cap_source, (0, 0))
    cap_height = 16
    cap = pygame.transform.smoothscale(solid_cap, (size, cap_height)).convert()

    tile = base_tile.copy()
    tile.blit(cap, (0, 0))
    pygame.draw.line(tile, (12, 17, 21), (0, cap_height), (size - 1, cap_height), 2)
    return tile


def _build_clean_spike(width: int = TRAP_WIDTH, height: int = TRAP_HEIGHT) -> pygame.Surface:
    """Load, de-fringe, flip upright, and resize the spike trap."""
    raw = pygame.image.load(_asset_path(35)).convert_alpha()
    bounds = raw.get_bounding_rect(min_alpha=96)
    trimmed = raw.subsurface(bounds).copy()
    upright = pygame.transform.flip(trimmed, False, True)
    return pygame.transform.smoothscale(upright, (width, height))


def platform_art_height(width: int) -> int:
    """Return the displayed height for a resized floating platform."""
    if width <= 64:
        return 58
    return max(24, round(width * 0.26))


def make_floating_platform(
    x: int,
    y: int,
    original_width: int,
    collision_height: int,
    ground_segments: list[pygame.Rect],
) -> pygame.Rect:
    """Resize around the old center and keep the artwork clear of ground."""
    width = PLATFORM_WIDTHS.get(original_width, original_width)
    left = x + (original_width - width) // 2
    art_height = platform_art_height(width)
    overlapping_ground = [
        ground.top
        for ground in ground_segments
        if left < ground.right and left + width > ground.left
    ]
    if overlapping_ground:
        highest_ground = min(overlapping_ground)
        y = min(y, highest_ground - art_height - PLATFORM_CLEARANCE)
    return pygame.Rect(left, y, width, collision_height)


class DungeonBackground:
    """Full masonry backdrop with deliberate openings onto the ossuary art."""

    def __init__(self, *, seed: int, wall_tint: tuple[int, int, int]) -> None:
        source = pygame.image.load(
            ASSET_ROOT / "level_3_background.jpg"
        ).convert()
        target_width = round(SCREEN_WIDTH * 1.22)
        scale = target_width / source.get_width()
        self.backdrop = pygame.transform.scale(
            source,
            (target_width, round(source.get_height() * scale)),
        )

        self.wall_tiles = [
            _fit_background_tile(_load(number))
            for number in (6, 7, 14, 15, 16)
        ]
        self.opening_tiles = [
            _fit_background_tile(_load(number))
            for number in (22, 24, 25)
        ]
        self.ceiling_tiles = [_load(number) for number in (30, 31, 32, 33)]
        self.hanging_tiles = [_load(number) for number in (34, 35, 36, 37, 38, 39)]

        for image in self.wall_tiles + self.opening_tiles:
            image.fill((*wall_tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
        for image in self.ceiling_tiles + self.hanging_tiles:
            image.fill((*wall_tint, 255), special_flags=pygame.BLEND_RGBA_MULT)

        self.seed = seed
        self.dust_layer = pygame.Surface(
            (SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA
        )
        rng = random.Random(seed)
        self.dust = [
            [
                rng.uniform(0, SCREEN_WIDTH),
                rng.uniform(50, SCREEN_HEIGHT - 45),
                rng.uniform(2.0, 7.0),
                rng.uniform(-4.0, 2.0),
                rng.choice((1, 1, 1, 2)),
                rng.randint(18, 45),
            ]
            for _ in range(DUST_COUNT)
        ]

    def update(self, dt: float) -> None:
        for particle in self.dust:
            particle[0] += particle[2] * dt
            particle[1] += particle[3] * dt
            if particle[0] > SCREEN_WIDTH + 3:
                particle[0] = -3
            if particle[1] < 35:
                particle[1] = SCREEN_HEIGHT - 45
            elif particle[1] > SCREEN_HEIGHT - 30:
                particle[1] = 45

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        self._draw_backdrop(surface, camera_x, camera_y)
        self._draw_wall_field(surface, camera_x, camera_y)
        self._draw_ceiling(surface, camera_x, camera_y)
        self._draw_dust(surface)

    def _draw_backdrop(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        horizontal_travel = max(0, self.backdrop.get_width() - SCREEN_WIDTH)
        vertical_travel = max(0, self.backdrop.get_height() - SCREEN_HEIGHT)
        x = -min(horizontal_travel, round(camera_x * 0.03))
        y = -round(vertical_travel * 0.42) - round(camera_y * 0.035)
        surface.fill((8, 11, 16))
        surface.blit(self.backdrop, (x, y))

    def _draw_wall_field(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        tile_width, tile_height = BACKGROUND_WALL_STEP
        parallax_x = round(camera_x * 0.12)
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
                value = (
                    column * 37 + row * 19 + self.seed * 7
                ) & 0x7FFFFFFF
                # Openings are intentional and sparse; the rest of the viewport
                # remains covered by masonry as requested.
                if row > 0 and value % 17 == 4:
                    image = self.opening_tiles[(value // 17) % len(self.opening_tiles)]
                else:
                    variant = 0 if value % 10 < 7 else 1 + value % 4
                    image = self.wall_tiles[variant]
                surface.blit(image, (x, y))
                x += tile_width
                column += 1
            y += tile_height
            row += 1

        shade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        shade.fill((2, 4, 7, 108))
        surface.blit(shade, (0, 0))

    def _draw_ceiling(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        x = -round((camera_x * 0.16) % 175) - 175
        ceiling_y = -52 - round(camera_y * 0.10)
        index = 0
        while x < SCREEN_WIDTH:
            image = self.ceiling_tiles[(index + self.seed) % len(self.ceiling_tiles)]
            surface.blit(image, (x, ceiling_y))
            if (index + self.seed) % 4 == 1:
                hanging = self.hanging_tiles[(index + self.seed) % len(self.hanging_tiles)]
                surface.blit(hanging, (x + image.get_width() // 2, ceiling_y + 70))
            x += max(120, image.get_width() - 8)
            index += 1

    def _draw_dust(self, surface: pygame.Surface) -> None:
        self.dust_layer.fill((0, 0, 0, 0))
        for x, y, _, _, size, alpha in self.dust:
            pygame.draw.circle(
                self.dust_layer,
                (151, 164, 172, alpha),
                (round(x), round(y)),
                size,
            )
        surface.blit(self.dust_layer, (0, 0))


class DungeonTileset:
    """Draw collision geometry with the new shared structural sprites."""

    def __init__(self, *, seed: int) -> None:
        self.seed = seed
        self.wall_tiles = [
            _clean_solid_brick_tile(number)
            for number in (1, 2)
        ]
        self.ground_tiles = [
            _build_ground_cap_tile(self.wall_tiles[index % len(self.wall_tiles)], cap_number)
            for index, cap_number in enumerate((48, 49, 50))
        ]
        self.platform_tiles = [_load(number) for number in (48, 49, 50, 51, 52)]
        self.entrance = _load(22)
        self.exit = _load(24)
        self.checkpoint = _load(50)
        self.spike = _build_clean_spike()

        for image in self.wall_tiles + self.ground_tiles + self.platform_tiles:
            image.fill(STRUCTURE_TINT, special_flags=pygame.BLEND_RGBA_MULT)
        self.spike.fill(STRUCTURE_TINT, special_flags=pygame.BLEND_RGBA_MULT)

    def draw_ground(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        camera_x: int,
        camera_y: int,
        segment_index: int,
    ) -> None:
        screen_rect = rect.move(-camera_x, -camera_y)
        previous_clip = surface.get_clip()
        surface.set_clip(screen_rect.clip(surface.get_rect()))

        tile_width, tile_height = WALL_STEP
        row = 0
        for y in range(screen_rect.top, screen_rect.bottom, tile_height):
            column = 0
            for x in range(screen_rect.left, screen_rect.right, tile_width):
                if row == 0:
                    value = segment_index * 5 + column * 3 + self.seed
                    image = self.ground_tiles[value % len(self.ground_tiles)]
                else:
                    value = segment_index * 11 + row * 7 + column * 3 + self.seed
                    image = self.wall_tiles[value % len(self.wall_tiles)]
                surface.blit(image, (x, y))
                column += 1
            row += 1

        surface.set_clip(previous_clip)

    def draw_platform(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        camera_y: int,
    ) -> None:
        if platform.width <= 64:
            source = self.platform_tiles[(platform.x // 144) % 3]
        else:
            source = self.platform_tiles[3 + (platform.x // 240) % 2]
        image = pygame.transform.scale(
            source,
            (platform.width, platform_art_height(platform.width)),
        )
        surface.blit(image, (platform.x - camera_x, platform.y - camera_y))

    def draw_spikes(
        self,
        surface: pygame.Surface,
        x: int,
        floor_y: int,
        width: int,
        camera_x: int,
        camera_y: int,
    ) -> None:
        draw_x = x - camera_x
        right = draw_x + width
        y = floor_y - camera_y - self.spike.get_height()
        while draw_x < right:
            surface.blit(self.spike, (draw_x, y))
            draw_x += self.spike.get_width()
