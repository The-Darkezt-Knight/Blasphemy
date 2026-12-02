"""Level 2 crypt geometry, hazards, checkpoints, and rendering."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


LEVEL_TWO_WIDTH = 9600
CRYPT_FLOOR_Y = 670
PIXEL_SCALE = 3
SPIKE_DAMAGE = 18
CHECKPOINT_GLOW_DURATION = 0.65


@dataclass(frozen=True)
class PlatformSpec:
    x: int
    y: int
    width: int


@dataclass(frozen=True)
class SpikeSpec:
    x: int
    floor_y: int
    width: int


@dataclass(frozen=True)
class DecorationSpec:
    asset: str
    x: int
    floor_y: int = CRYPT_FLOOR_Y
    foreground: bool = False
    flip: bool = False


GROUND_LAYOUT = (
    (0, 670, 1100),
    (1280, 670, 900),
    (2370, 620, 760),
    (3320, 670, 1080),
    (4590, 590, 620),
    (5400, 670, 1080),
    (6690, 620, 850),
    (7750, 670, 820),
    (8780, 670, 820),
)

PLATFORM_LAYOUT = (
    PlatformSpec(500, 520, 240),
    PlatformSpec(850, 410, 144),
    PlatformSpec(1440, 525, 288),
    PlatformSpec(1880, 430, 192),
    PlatformSpec(2225, 510, 144),
    PlatformSpec(2690, 455, 240),
    PlatformSpec(3160, 535, 144),
    PlatformSpec(3530, 485, 240),
    PlatformSpec(3970, 390, 192),
    PlatformSpec(4430, 520, 144),
    PlatformSpec(4810, 425, 240),
    PlatformSpec(5260, 520, 144),
    PlatformSpec(5740, 460, 288),
    PlatformSpec(6220, 360, 192),
    PlatformSpec(6550, 515, 144),
    PlatformSpec(7020, 430, 240),
    PlatformSpec(7550, 525, 144),
    PlatformSpec(8000, 445, 240),
    PlatformSpec(8500, 535, 144),
    PlatformSpec(9010, 460, 288),
)

SPIKE_LAYOUT = (
    SpikeSpec(740, 670, 96),
    SpikeSpec(1540, 670, 96),
    SpikeSpec(1980, 670, 96),
    SpikeSpec(2580, 620, 96),
    SpikeSpec(3770, 670, 144),
    SpikeSpec(4740, 590, 96),
    SpikeSpec(5830, 670, 144),
    SpikeSpec(6910, 620, 96),
    SpikeSpec(8100, 670, 144),
    SpikeSpec(9060, 670, 96),
)

DECORATION_LAYOUT = (
    DecorationSpec("pillar", 360),
    DecorationSpec("urn", 910, foreground=True),
    DecorationSpec("sarcophagus", 1500),
    DecorationSpec("relief", 1960),
    DecorationSpec("pillar", 2500, 620),
    DecorationSpec("urn", 3020, 620, foreground=True, flip=True),
    DecorationSpec("sarcophagus", 3520),
    DecorationSpec("broken_wall", 4150),
    DecorationSpec("relief", 4800, 590),
    DecorationSpec("pillar", 5550),
    DecorationSpec("urn", 6250, foreground=True),
    DecorationSpec("sarcophagus", 6870, 620, flip=True),
    DecorationSpec("relief", 7330, 620),
    DecorationSpec("broken_wall", 7920),
    DecorationSpec("pillar", 8350),
    DecorationSpec("urn", 9020, foreground=True, flip=True),
)


class LevelTwo:
    """An enemy-free crypt traversal preview assembled from the Level 2 art."""

    hazard_damage = SPIKE_DAMAGE

    def __init__(self) -> None:
        self.world_width = LEVEL_TWO_WIDTH
        self.ground_segments = [
            pygame.Rect(x, y, width, 330) for x, y, width in GROUND_LAYOUT
        ]
        self.floating_platforms = [
            pygame.Rect(spec.x, spec.y, spec.width, 22)
            for spec in PLATFORM_LAYOUT
        ]
        self.hazard_rects = [
            pygame.Rect(spec.x + 5, spec.floor_y - 32, spec.width - 10, 32)
            for spec in SPIKE_LAYOUT
        ]
        self.boundaries = [
            pygame.Rect(-40, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(LEVEL_TWO_WIDTH, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(0, -40, LEVEL_TWO_WIDTH, 40),
        ]

        self.spawn_point = pygame.Vector2(120, CRYPT_FLOOR_Y - 72)
        self.checkpoints = [
            self.spawn_point.copy(),
            pygame.Vector2(3440, CRYPT_FLOOR_Y - 72),
            pygame.Vector2(6810, 620 - 72),
        ]
        self.active_checkpoint = 0
        self.checkpoint_glow_index: int | None = None
        self.checkpoint_glow_remaining = 0.0

        root = Path("animations") / "level 2 assets"
        self.wall_tile = self._load_scaled(root / "lvl2_stone_wall.png")
        self.broken_wall = self._load_scaled(
            root / "lvl2_stone_wall_broken.png"
        )
        self.decorations = {
            "pillar": self._load_scaled(root / "lvl2_pillar_tomb.png"),
            "sarcophagus": self._load_scaled(root / "lvl2_sarcophagus.png"),
            "urn": self._load_scaled(root / "lvl2_urn_cluster.png"),
            "relief": self._load_scaled(root / "lvl2_wall_relief_arch.png"),
            "broken_wall": self.broken_wall,
        }

        atlas = pygame.image.load(root / "Tilesetv3.png").convert_alpha()
        self.platform_tiles = (
            self._atlas_region(atlas, 9, 9, 1, 1),
            self._atlas_region(atlas, 10, 9, 1, 1),
            self._atlas_region(atlas, 11, 9, 1, 1),
        )
        self.spike_tile = self._atlas_region(atlas, 4, 19, 1, 1)
        self.exit_image = self._atlas_region(atlas, 0, 29, 2, 3)
        self.entrance_image_rect = self.exit_image.get_rect(
            midbottom=(62, CRYPT_FLOOR_Y + 4)
        )
        self.exit_rect = pygame.Rect(9380, CRYPT_FLOOR_Y - 170, 110, 170)
        self.exit_image_rect = self.exit_image.get_rect(
            midbottom=(self.exit_rect.centerx, CRYPT_FLOOR_Y + 4)
        )

        checkpoint_source = self.decorations["relief"]
        self.checkpoint_inactive = checkpoint_source.copy()
        self.checkpoint_inactive.fill(
            (72, 70, 92, 190), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.checkpoint_active = checkpoint_source.copy()
        self.checkpoint_active.fill(
            (132, 145, 215, 255), special_flags=pygame.BLEND_RGBA_MULT
        )

    @staticmethod
    def _load_scaled(path: Path) -> pygame.Surface:
        image = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(
            image,
            (image.get_width() * PIXEL_SCALE, image.get_height() * PIXEL_SCALE),
        )

    @staticmethod
    def _atlas_region(
        atlas: pygame.Surface,
        column: int,
        row: int,
        width_in_tiles: int,
        height_in_tiles: int,
    ) -> pygame.Surface:
        source = pygame.Rect(
            column * 16,
            row * 16,
            width_in_tiles * 16,
            height_in_tiles * 16,
        )
        image = atlas.subsurface(source).copy()
        return pygame.transform.scale(
            image,
            (
                image.get_width() * PIXEL_SCALE,
                image.get_height() * PIXEL_SCALE,
            ),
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
                round(checkpoint.y) - 170,
                180,
                280,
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
        self._draw_exit(surface, camera_x, camera_y)
        self._draw_checkpoints(surface, camera_x, camera_y)

        for ground in self.ground_segments:
            if ground.colliderect(viewport):
                self._draw_wall_rect(surface, ground, camera_x, camera_y)

        for platform in self.floating_platforms:
            if platform.colliderect(viewport):
                self._draw_platform(surface, platform, camera_x, camera_y)

        for spec in SPIKE_LAYOUT:
            spike_bounds = pygame.Rect(
                spec.x, spec.floor_y - 48, spec.width, 48
            )
            if spike_bounds.colliderect(viewport):
                self._draw_spikes(surface, spec, camera_x, camera_y)

    def draw_foreground(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int = 0,
        actor_rects: tuple[pygame.Rect, ...] = (),
    ) -> None:
        self._draw_decorations(surface, camera_x, camera_y, foreground=True)

    def _draw_wall_rect(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        camera_x: int,
        camera_y: int,
    ) -> None:
        screen_rect = rect.move(-camera_x, -camera_y)
        previous_clip = surface.get_clip()
        surface.set_clip(screen_rect.clip(surface.get_rect()))
        for y in range(screen_rect.top, screen_rect.bottom, self.wall_tile.get_height()):
            for x in range(
                screen_rect.left, screen_rect.right, self.wall_tile.get_width()
            ):
                surface.blit(self.wall_tile, (x, y))
        surface.set_clip(previous_clip)
        pygame.draw.line(
            surface,
            (125, 124, 174),
            screen_rect.topleft,
            screen_rect.topright,
            width=3,
        )

    def _draw_platform(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        camera_y: int,
    ) -> None:
        left_tile, middle_tile, right_tile = self.platform_tiles
        x = platform.left - camera_x
        y = platform.top - camera_y - 10
        surface.blit(left_tile, (x, y))
        middle_start = x + left_tile.get_width()
        middle_end = platform.right - camera_x - right_tile.get_width()
        while middle_start < middle_end:
            surface.blit(middle_tile, (middle_start, y))
            middle_start += middle_tile.get_width()
        surface.blit(right_tile, (platform.right - camera_x - right_tile.get_width(), y))

    def _draw_spikes(
        self,
        surface: pygame.Surface,
        spec: SpikeSpec,
        camera_x: int,
        camera_y: int,
    ) -> None:
        x = spec.x - camera_x
        y = spec.floor_y - camera_y - self.spike_tile.get_height()
        right = x + spec.width
        while x < right:
            surface.blit(self.spike_tile, (x, y))
            x += self.spike_tile.get_width()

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
                midbottom=(spec.x - camera_x, spec.floor_y - camera_y + 8)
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
                    round(checkpoint.y + 72 - camera_y + 5),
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
                glow.fill((35, 35, 65, 0), special_flags=pygame.BLEND_RGBA_ADD)
                glow.set_alpha(round(105 * max(0.0, pulse)))
                for offset in ((-4, 0), (4, 0), (0, -4), (0, 4)):
                    surface.blit(glow, rect.move(*offset))
            surface.blit(image, rect)

    def _draw_exit(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for world_rect in (self.entrance_image_rect, self.exit_image_rect):
            rect = world_rect.move(-camera_x, -camera_y)
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(self.exit_image, rect)
