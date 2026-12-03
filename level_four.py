"""Level 4 heretic cathedral geometry, checkpoints, and rendering."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import PLAYER_HEIGHT, SCREEN_HEIGHT, SCREEN_WIDTH


LEVEL_FOUR_WIDTH = 9400
CATHEDRAL_FLOOR_Y = 670
CHECKPOINT_VISIBLE_HEIGHT = PLAYER_HEIGHT + 16
CHECKPOINT_GLOW_DURATION = 0.65

GROUND_TILE_WIDTH = 128
GROUND_CAP_HEIGHT = 72
GROUND_SUB_HEIGHT = 120
PLATFORM_CLEARANCE = 18

NEW_ASSET_ROOT = Path("animations") / "new assets" / "level 4 assets"
LEGACY_ASSET_ROOT = Path("animations") / "level 4 assets"

# (asset_number, target_width, target_height)
PLATFORM_STYLES: dict[int, tuple[int, int, int]] = {
    192: (33, 144, 52),
    240: (35, 186, 84),
    288: (37, 196, 86),
}


@dataclass(frozen=True)
class PlatformSpec:
    x: int
    y: int
    width: int


@dataclass(frozen=True)
class DecorationSpec:
    asset: str
    x: int
    floor_y: int = CATHEDRAL_FLOOR_Y
    foreground: bool = False
    flip: bool = False


GROUND_LAYOUT = (
    (0, 670, 1100),
    (1280, 640, 870),
    (2330, 580, 820),
    (3330, 670, 970),
    (4490, 560, 680),
    (5350, 670, 1010),
    (6540, 620, 790),
    (7510, 670, 800),
    (8490, 610, 910),
)

PLATFORM_LAYOUT = (
    PlatformSpec(390, 510, 240),
    PlatformSpec(760, 390, 192),
    PlatformSpec(1090, 500, 192),
    PlatformSpec(1450, 455, 288),
    PlatformSpec(1920, 350, 192),
    PlatformSpec(2200, 490, 192),
    PlatformSpec(2550, 415, 240),
    PlatformSpec(2910, 315, 192),
    PlatformSpec(3190, 500, 192),
    PlatformSpec(3560, 430, 288),
    PlatformSpec(4030, 330, 192),
    PlatformSpec(4320, 490, 192),
    PlatformSpec(4660, 380, 288),
    PlatformSpec(5140, 485, 192),
    PlatformSpec(5580, 430, 240),
    PlatformSpec(5980, 325, 192),
    PlatformSpec(6380, 495, 192),
    PlatformSpec(6750, 410, 288),
    PlatformSpec(7210, 315, 192),
    PlatformSpec(7400, 500, 192),
    PlatformSpec(7790, 420, 240),
    PlatformSpec(8190, 330, 192),
    PlatformSpec(8380, 490, 192),
    PlatformSpec(8740, 405, 288),
)

DECORATION_LAYOUT = (
    DecorationSpec("pillar", 300),
    DecorationSpec("candelabra", 700, foreground=True),
    DecorationSpec("arch_pillar", 1005),
    DecorationSpec("pillar", 1380, 640),
    DecorationSpec("banner", 1380, 640 - 118),
    DecorationSpec("candelabra", 1810, 640, foreground=True),
    DecorationSpec("arch_pillar_alt", 2020, 640),
    DecorationSpec("pillar", 2845, 580),
    DecorationSpec("candelabra", 3060, 580, foreground=True),
    DecorationSpec("arch_pillar", 3480),
    DecorationSpec("candelabra", 3920, foreground=True),
    DecorationSpec("pillar", 4245),
    DecorationSpec("pillar", 4590, 560),
    DecorationSpec("banner", 4590, 560 - 118, flip=True),
    DecorationSpec("candelabra", 5040, 560, foreground=True),
    DecorationSpec("arch_pillar_alt", 5480),
    DecorationSpec("pillar", 5900),
    DecorationSpec("banner", 5900, 670 - 118),
    DecorationSpec("rubble", 6245),
    DecorationSpec("candelabra", 6900, 620, foreground=True),
    DecorationSpec("pillar", 7110, 620),
    DecorationSpec("pillar", 7690),
    DecorationSpec("candelabra", 8130, foreground=True, flip=True),
    DecorationSpec("arch_pillar", 8665, 610),
    DecorationSpec("pillar", 9055, 610),
    DecorationSpec("banner", 9055, 610 - 118, flip=True),
)


def _new_asset_path(number: int) -> Path:
    return NEW_ASSET_ROOT / f"level_4_assets-Photoroom_{number:02d}.png"


def _trim_inset(image: pygame.Surface, inset: int = 4) -> pygame.Surface:
    width = max(1, image.get_width() - inset * 2)
    height = max(1, image.get_height() - inset * 2)
    return image.subsurface(pygame.Rect(inset, inset, width, height)).copy()


def _load_solid_tile(number: int, size: tuple[int, int]) -> pygame.Surface:
    raw = pygame.image.load(_new_asset_path(number)).convert_alpha()
    cropped = _trim_inset(raw, inset=4)
    solid = pygame.Surface(cropped.get_size())
    solid.fill((14, 14, 19))
    solid.blit(cropped, (0, 0))
    return pygame.transform.smoothscale(solid, size).convert()


def _load_clean_cutout(number: int, size: tuple[int, int]) -> pygame.Surface:
    raw = pygame.image.load(_new_asset_path(number)).convert_alpha()
    cropped = _trim_inset(raw, inset=4)
    return pygame.transform.smoothscale(cropped, size)


def _make_floating_platform(
    spec: PlatformSpec, ground_segments: list[pygame.Rect]
) -> tuple[pygame.Rect, int]:
    """Size each cathedral platform realistically and clear of floor geometry."""
    asset_number, width, art_height = PLATFORM_STYLES.get(
        spec.width, (34, spec.width, 62)
    )
    left = spec.x + (spec.width - width) // 2
    y = spec.y
    overlapping_ground = [
        ground.top
        for ground in ground_segments
        if left < ground.right and left + width > ground.left
    ]
    if overlapping_ground:
        highest_ground = min(overlapping_ground)
        y = min(y, highest_ground - art_height - PLATFORM_CLEARANCE)
    return pygame.Rect(left, y, width, 24), asset_number


class LevelFour:
    """Heretic cathedral geometry, checkpoints, and exit portal."""

    hazard_damage = 0

    def __init__(self) -> None:
        self.world_width = LEVEL_FOUR_WIDTH
        self.ground_segments = [
            pygame.Rect(x, y, width, 340) for x, y, width in GROUND_LAYOUT
        ]
        self.floating_platforms: list[pygame.Rect] = []
        self.platform_variants: list[int] = []
        for spec in PLATFORM_LAYOUT:
            rect, variant = _make_floating_platform(spec, self.ground_segments)
            self.floating_platforms.append(rect)
            self.platform_variants.append(variant)

        # Alternate adjacent mid-width ledges across _33 / _34 / _36 for variety.
        for index, rect in enumerate(self.floating_platforms):
            if rect.width == 144 and index % 2 == 1:
                self.platform_variants[index] = 34
            elif rect.width == 186 and index % 2 == 1:
                self.platform_variants[index] = 36

        self.hazard_rects: list[pygame.Rect] = []
        self.boundaries = [
            pygame.Rect(-40, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(LEVEL_FOUR_WIDTH, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(0, -40, LEVEL_FOUR_WIDTH, 40),
        ]

        self.spawn_point = pygame.Vector2(120, CATHEDRAL_FLOOR_Y - 72)
        self.checkpoints = [
            self.spawn_point.copy(),
            pygame.Vector2(2470, 580 - 72),
            pygame.Vector2(6680, 620 - 72),
        ]
        self.active_checkpoint = 0
        self.checkpoint_glow_index: int | None = None
        self.checkpoint_glow_remaining = 0.0

        self.ground_cap_tiles = [
            _load_solid_tile(number, (GROUND_TILE_WIDTH, GROUND_CAP_HEIGHT))
            for number in (25, 26, 27)
        ]
        self.ground_wide_cap = _load_solid_tile(
            28, (GROUND_TILE_WIDTH * 2, GROUND_CAP_HEIGHT)
        )
        self.ground_sub_tiles = [
            _load_solid_tile(number, (GROUND_TILE_WIDTH, GROUND_SUB_HEIGHT))
            for number in (1, 2)
        ]
        for tile in self.ground_cap_tiles + [self.ground_wide_cap] + self.ground_sub_tiles:
            tile.fill((218, 212, 224, 255), special_flags=pygame.BLEND_RGBA_MULT)

        self.platform_sprites: dict[int, pygame.Surface] = {
            33: _load_clean_cutout(33, (144, 52)),
            34: _load_clean_cutout(34, (144, 58)),
            35: _load_clean_cutout(35, (186, 84)),
            36: _load_clean_cutout(36, (186, 64)),
            37: _load_clean_cutout(37, (196, 86)),
        }

        pillar_raw = pygame.image.load(
            LEGACY_ASSET_ROOT / "lvl4_pillar.png"
        ).convert_alpha()
        banner_raw = pygame.image.load(
            LEGACY_ASSET_ROOT / "lvl4_banner_heretic.png"
        ).convert_alpha()
        candelabra_raw = pygame.image.load(
            LEGACY_ASSET_ROOT / "lvl4_candelabra.png"
        ).convert_alpha()
        candelabra_cropped = candelabra_raw.subsurface(
            candelabra_raw.get_bounding_rect(min_alpha=4)
        ).copy()

        pillar_sprite = pygame.transform.scale(pillar_raw, (64, 256))
        pillar_sprite.fill((212, 186, 198, 255), special_flags=pygame.BLEND_RGBA_MULT)

        self.decorations: dict[str, pygame.Surface] = {
            # 64x256 stone column (~3.5x player height)
            "pillar": pillar_sprite,
            # Open gothic stone archways (~2.3x player height clearance)
            "arch_pillar": _load_clean_cutout(17, (168, 228)),
            "arch_pillar_alt": _load_clean_cutout(18, (168, 228)),
            # Low ruined cathedral stone rubble (~1.15x player height)
            "rubble": _load_clean_cutout(31, (120, 88)),
            # Tall standing candelabra (~1.2x player height)
            "candelabra": pygame.transform.scale(
                candelabra_cropped,
                (
                    round(
                        candelabra_cropped.get_width()
                        * CHECKPOINT_VISIBLE_HEIGHT
                        / candelabra_cropped.get_height()
                    ),
                    CHECKPOINT_VISIBLE_HEIGHT,
                ),
            ),
            # Hanging cathedral banner (~1.3x player height, mounted on pillars)
            "banner": pygame.transform.scale(banner_raw, (46, 92)),
        }

        self.entrance_image = _load_clean_cutout(17, (172, 236))
        self.entrance_image.fill(
            (175, 190, 200, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.exit_image = _load_clean_cutout(18, (172, 236))
        self.exit_image.fill(
            (225, 160, 160, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.entrance_image_rect = self.entrance_image.get_rect(
            midbottom=(104, CATHEDRAL_FLOOR_Y + 4)
        )
        self.exit_rect = pygame.Rect(9150, 610 - 236, 120, 236)
        self.exit_image_rect = self.exit_image.get_rect(
            midbottom=(self.exit_rect.centerx, 610 + 4)
        )

        checkpoint = self.decorations["candelabra"].copy()
        self.checkpoint_inactive = checkpoint.copy()
        self.checkpoint_inactive.fill(
            (110, 105, 118, 210), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.checkpoint_active = checkpoint.copy()
        self.checkpoint_active.fill(
            (165, 210, 220, 255), special_flags=pygame.BLEND_RGBA_MULT
        )

    @property
    def collision_rects(self) -> list[pygame.Rect]:
        return self.ground_segments + self.boundaries

    @property
    def one_way_platforms(self) -> list[pygame.Rect]:
        return self.floating_platforms

    @property
    def respawn_point(self) -> pygame.Vector2:
        return self.checkpoints[self.active_checkpoint].copy()

    def update_checkpoint(self, player_rect: pygame.Rect, dt: float) -> None:
        if self.checkpoint_glow_remaining > 0.0:
            self.checkpoint_glow_remaining = max(
                0.0, self.checkpoint_glow_remaining - dt
            )
            if self.checkpoint_glow_remaining == 0.0:
                self.checkpoint_glow_index = None

        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            if index <= self.active_checkpoint:
                continue
            trigger = pygame.Rect(
                round(checkpoint.x) - 90,
                round(checkpoint.y) - 150,
                180,
                260,
            )
            if player_rect.colliderect(trigger):
                self.active_checkpoint = index
                self.checkpoint_glow_index = index
                self.checkpoint_glow_remaining = CHECKPOINT_GLOW_DURATION
                break

    def reached_exit(self, player_rect: pygame.Rect) -> bool:
        return player_rect.colliderect(self.exit_rect)

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int = 0) -> None:
        viewport = pygame.Rect(camera_x, camera_y, SCREEN_WIDTH, SCREEN_HEIGHT)
        self._draw_decorations(surface, camera_x, camera_y, foreground=False)
        self._draw_entrance_and_exit(surface, camera_x, camera_y)
        self._draw_checkpoints(surface, camera_x, camera_y)

        for index, ground in enumerate(self.ground_segments):
            if ground.colliderect(viewport):
                self._draw_ground_segment(surface, ground, camera_x, camera_y, index)
        for index, platform in enumerate(self.floating_platforms):
            if platform.colliderect(viewport):
                self._draw_platform(
                    surface,
                    platform,
                    self.platform_variants[index],
                    camera_x,
                    camera_y,
                )

    def draw_foreground(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int = 0,
        actor_rects: tuple[pygame.Rect, ...] = (),
    ) -> None:
        self._draw_decorations(surface, camera_x, camera_y, foreground=True)

    def _draw_ground_segment(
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

        x = screen_rect.left
        column = 0
        while x < screen_rect.right:
            remaining = screen_rect.right - x
            selector = segment_index * 7 + column * 3
            if remaining >= GROUND_TILE_WIDTH * 2 and selector % 5 == 0:
                tile = self.ground_wide_cap
                advance = GROUND_TILE_WIDTH * 2
            else:
                tile = self.ground_cap_tiles[selector % len(self.ground_cap_tiles)]
                advance = GROUND_TILE_WIDTH
            surface.blit(tile, (x, screen_rect.top))
            x += advance
            column += 1

        row = 1
        y = screen_rect.top + GROUND_CAP_HEIGHT
        while y < screen_rect.bottom:
            x = screen_rect.left
            column = 0
            while x < screen_rect.right:
                sub_tile = self.ground_sub_tiles[
                    (segment_index * 11 + row * 5 + column) % len(self.ground_sub_tiles)
                ]
                surface.blit(sub_tile, (x, y))
                x += GROUND_TILE_WIDTH
                column += 1
            y += GROUND_SUB_HEIGHT
            row += 1

        surface.set_clip(previous_clip)

    def _draw_platform(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        variant: int,
        camera_x: int,
        camera_y: int,
    ) -> None:
        image = self.platform_sprites[variant]
        surface.blit(image, (platform.x - camera_x, platform.y - camera_y))

    def _draw_decorations(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int,
        *,
        foreground: bool,
    ) -> None:
        for spec in DECORATION_LAYOUT:
            if spec.foreground != foreground:
                continue
            image = self.decorations[spec.asset]
            if spec.flip:
                image = pygame.transform.flip(image, True, False)
            rect = image.get_rect(
                midbottom=(spec.x - camera_x, spec.floor_y - camera_y + 4)
            )
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(image, rect)

    def _draw_checkpoints(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            image = (
                self.checkpoint_active
                if index <= self.active_checkpoint
                else self.checkpoint_inactive
            )
            rect = image.get_rect(
                midbottom=(
                    round(checkpoint.x - camera_x),
                    round(checkpoint.y + 72 - camera_y + 2),
                )
            )
            if rect.right < 0 or rect.left > SCREEN_WIDTH:
                continue
            if (
                self.checkpoint_glow_index == index
                and self.checkpoint_glow_remaining > 0.0
            ):
                elapsed = CHECKPOINT_GLOW_DURATION - self.checkpoint_glow_remaining
                pulse = math.sin(math.pi * elapsed / CHECKPOINT_GLOW_DURATION)
                glow = image.copy()
                glow.fill((35, 57, 61, 0), special_flags=pygame.BLEND_RGBA_ADD)
                glow.set_alpha(round(120 * max(0.0, pulse)))
                for offset in ((-4, 0), (4, 0), (0, -4), (0, 4)):
                    surface.blit(glow, rect.move(*offset))
            surface.blit(image, rect)

    def _draw_entrance_and_exit(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for image, world_rect in (
            (self.entrance_image, self.entrance_image_rect),
            (self.exit_image, self.exit_image_rect),
        ):
            rect = world_rect.move(-camera_x, -camera_y)
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(image, rect)
