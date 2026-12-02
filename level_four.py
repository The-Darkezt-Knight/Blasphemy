"""Level 4 heretic cathedral geometry, checkpoints, and rendering."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


LEVEL_FOUR_WIDTH = 9400
CATHEDRAL_FLOOR_Y = 670
PIXEL_SCALE = 3
CHECKPOINT_GLOW_DURATION = 0.65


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
    DecorationSpec("arch", 330),
    DecorationSpec("candelabra", 870, foreground=True),
    DecorationSpec("banner", 1370, 640),
    DecorationSpec("pillar", 1780, 640),
    DecorationSpec("window", 2490, 580),
    DecorationSpec("candelabra", 2940, 580, foreground=True),
    DecorationSpec("arch", 3560),
    DecorationSpec("banner", 4080, flip=True),
    DecorationSpec("pillar", 4580, 560),
    DecorationSpec("broken_window", 4920, 560),
    DecorationSpec("candelabra", 5740, foreground=True),
    DecorationSpec("arch", 6170),
    DecorationSpec("banner", 6740, 620),
    DecorationSpec("pillar", 7160, 620),
    DecorationSpec("broken_window", 7720),
    DecorationSpec("candelabra", 8050, foreground=True, flip=True),
    DecorationSpec("window", 8580, 610),
)


class LevelFour:
    """An enemy-free ascent through a desecrated cathedral."""

    hazard_damage = 0

    def __init__(self) -> None:
        self.world_width = LEVEL_FOUR_WIDTH
        self.ground_segments = [
            pygame.Rect(x, y, width, 340) for x, y, width in GROUND_LAYOUT
        ]
        self.floating_platforms = [
            pygame.Rect(spec.x, spec.y, spec.width, 24)
            for spec in PLATFORM_LAYOUT
        ]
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

        root = Path("animations") / "level 4 assets"
        self.wall_tile = self._load_scaled(root / "lvl4_wall_panel.png")
        self.wainscot = self._load_scaled(root / "lvl4_wall_wainscot.png")
        self.decorations = {
            "arch": self._load_scaled(root / "lvl4_arch.png"),
            "banner": self._load_scaled(root / "lvl4_banner_heretic.png"),
            "candelabra": self._load_scaled(root / "lvl4_candelabra.png"),
            "pillar": self._load_scaled(root / "lvl4_pillar.png"),
            "window": self._load_scaled(root / "lvl4_window_pointed.png"),
            "broken_window": self._load_scaled(
                root / "lvl4_window_broken.png"
            ),
        }

        raw_trim = pygame.image.load(
            root / "lvl4_wall_wainscot.png"
        ).convert_alpha()
        platform_source = raw_trim.subsurface((0, 0, 64, 16)).copy()
        self.platform_tile = pygame.transform.scale(
            platform_source,
            (
                platform_source.get_width() * PIXEL_SCALE,
                platform_source.get_height() * PIXEL_SCALE,
            ),
        )

        self.entrance_image = self.decorations["arch"].copy()
        self.entrance_image.fill(
            (75, 94, 94, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.exit_image = self.decorations["arch"].copy()
        self.exit_image.fill(
            (117, 65, 68, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.entrance_image_rect = self.entrance_image.get_rect(
            midbottom=(98, CATHEDRAL_FLOOR_Y + 5)
        )
        self.exit_rect = pygame.Rect(9160, 610 - 245, 120, 245)
        self.exit_image_rect = self.exit_image.get_rect(
            midbottom=(self.exit_rect.centerx, 610 + 5)
        )

        checkpoint = self.decorations["candelabra"]
        self.checkpoint_inactive = checkpoint.copy()
        self.checkpoint_inactive.fill(
            (75, 70, 76, 190), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.checkpoint_active = checkpoint.copy()
        self.checkpoint_active.fill(
            (116, 149, 153, 255), special_flags=pygame.BLEND_RGBA_MULT
        )

    @staticmethod
    def _load_scaled(path: Path) -> pygame.Surface:
        image = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(
            image,
            (image.get_width() * PIXEL_SCALE, image.get_height() * PIXEL_SCALE),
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

        for ground in self.ground_segments:
            if ground.colliderect(viewport):
                self._draw_wall_rect(surface, ground, camera_x, camera_y)
        for platform in self.floating_platforms:
            if platform.colliderect(viewport):
                self._draw_platform(surface, platform, camera_x, camera_y)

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
            for x in range(screen_rect.left, screen_rect.right, self.wall_tile.get_width()):
                surface.blit(self.wall_tile, (x, y))
        surface.set_clip(previous_clip)
        pygame.draw.line(
            surface,
            (83, 112, 108),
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
        screen_rect = platform.move(-camera_x, -camera_y)
        previous_clip = surface.get_clip()
        surface.set_clip(screen_rect.inflate(0, 28).clip(surface.get_rect()))
        x = screen_rect.left
        while x < screen_rect.right:
            surface.blit(self.platform_tile, (x, screen_rect.top - 8))
            x += self.platform_tile.get_width()
        surface.set_clip(previous_clip)
        pygame.draw.line(
            surface,
            (101, 130, 123),
            screen_rect.topleft,
            screen_rect.topright,
            width=2,
        )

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
                midbottom=(spec.x - camera_x, spec.floor_y - camera_y + 6)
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
