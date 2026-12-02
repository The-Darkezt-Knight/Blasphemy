"""Level 3 ossuary geometry, checkpoints, and rendering."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


LEVEL_THREE_WIDTH = 9000
OSSUARY_FLOOR_Y = 670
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
    floor_y: int = OSSUARY_FLOOR_Y
    foreground: bool = False
    flip: bool = False


GROUND_LAYOUT = (
    (0, 670, 1050),
    (1210, 620, 900),
    (2290, 670, 1000),
    (3460, 590, 680),
    (4320, 670, 1000),
    (5500, 610, 720),
    (6400, 670, 900),
    (7480, 600, 640),
    (8290, 670, 710),
)

PLATFORM_LAYOUT = (
    PlatformSpec(430, 520, 240),
    PlatformSpec(780, 410, 192),
    PlatformSpec(1110, 505, 192),
    PlatformSpec(1470, 455, 288),
    PlatformSpec(1950, 365, 192),
    PlatformSpec(2180, 510, 192),
    PlatformSpec(2630, 460, 240),
    PlatformSpec(3090, 390, 192),
    PlatformSpec(3350, 510, 192),
    PlatformSpec(3710, 430, 288),
    PlatformSpec(4160, 500, 192),
    PlatformSpec(4630, 455, 240),
    PlatformSpec(5070, 365, 192),
    PlatformSpec(5360, 510, 192),
    PlatformSpec(5760, 430, 288),
    PlatformSpec(6230, 500, 192),
    PlatformSpec(6740, 445, 240),
    PlatformSpec(7160, 350, 192),
    PlatformSpec(7380, 500, 192),
    PlatformSpec(7780, 420, 240),
    PlatformSpec(8160, 510, 192),
    PlatformSpec(8540, 440, 288),
)

DECORATION_LAYOUT = (
    DecorationSpec("alcove", 320),
    DecorationSpec("skulls", 850, foreground=True),
    DecorationSpec("pillar", 1350, 620),
    DecorationSpec("alcove", 1860, 620, flip=True),
    DecorationSpec("skulls", 2820, foreground=True, flip=True),
    DecorationSpec("pillar", 3120),
    DecorationSpec("alcove", 3650, 590),
    DecorationSpec("skulls", 4050, 590, foreground=True),
    DecorationSpec("pillar", 4530),
    DecorationSpec("alcove", 5050, flip=True),
    DecorationSpec("skulls", 6040, 610, foreground=True),
    DecorationSpec("pillar", 6500),
    DecorationSpec("alcove", 7040),
    DecorationSpec("skulls", 7650, 600, foreground=True, flip=True),
    DecorationSpec("pillar", 8380),
)


class LevelThree:
    """An enemy-free traversal through a buried bone ossuary."""

    hazard_damage = 0

    def __init__(self) -> None:
        self.world_width = LEVEL_THREE_WIDTH
        self.ground_segments = [
            pygame.Rect(x, y, width, 330) for x, y, width in GROUND_LAYOUT
        ]
        self.floating_platforms = [
            pygame.Rect(spec.x, spec.y, spec.width, 24)
            for spec in PLATFORM_LAYOUT
        ]
        self.hazard_rects: list[pygame.Rect] = []
        self.boundaries = [
            pygame.Rect(-40, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(LEVEL_THREE_WIDTH, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(0, -40, LEVEL_THREE_WIDTH, 40),
        ]

        self.spawn_point = pygame.Vector2(120, OSSUARY_FLOOR_Y - 72)
        self.checkpoints = [
            self.spawn_point.copy(),
            pygame.Vector2(2430, OSSUARY_FLOOR_Y - 72),
            pygame.Vector2(5630, 610 - 72),
        ]
        self.active_checkpoint = 0
        self.checkpoint_glow_index: int | None = None
        self.checkpoint_glow_remaining = 0.0

        root = Path("animations") / "level 3 assets"
        self.wall_tile = self._load_scaled(root / "lvl3_stone_wall.png")
        self.wall_hole_tile = self._load_scaled(
            root / "lvl3_stone_wall_hole.png"
        )
        self.decorations = {
            "pillar": self._load_scaled(root / "lvl3_pillar_bone.png"),
            "skulls": self._load_scaled(root / "lvl3_skull_pile.png"),
            "alcove": self._load_scaled(root / "lvl3_alcove.png"),
        }

        raw_wall = pygame.image.load(root / "lvl3_stone_wall.png").convert_alpha()
        platform_source = raw_wall.subsurface((0, 0, 64, 16)).copy()
        self.platform_tile = pygame.transform.scale(
            platform_source,
            (
                platform_source.get_width() * PIXEL_SCALE,
                platform_source.get_height() * PIXEL_SCALE,
            ),
        )

        self.entrance_image = self.decorations["alcove"].copy()
        self.entrance_image.fill(
            (86, 104, 112, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.exit_image = self.decorations["alcove"].copy()
        self.exit_image.fill(
            (132, 105, 78, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.entrance_image_rect = self.entrance_image.get_rect(
            midbottom=(76, OSSUARY_FLOOR_Y + 5)
        )
        self.exit_rect = pygame.Rect(8800, OSSUARY_FLOOR_Y - 210, 110, 210)
        self.exit_image_rect = self.exit_image.get_rect(
            midbottom=(self.exit_rect.centerx, OSSUARY_FLOOR_Y + 5)
        )

        checkpoint = self.decorations["skulls"]
        self.checkpoint_inactive = checkpoint.copy()
        self.checkpoint_inactive.fill(
            (83, 73, 78, 185), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.checkpoint_active = checkpoint.copy()
        self.checkpoint_active.fill(
            (124, 148, 166, 255), special_flags=pygame.BLEND_RGBA_MULT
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

        for index, ground in enumerate(self.ground_segments):
            if ground.colliderect(viewport):
                self._draw_wall_rect(surface, ground, camera_x, camera_y, index)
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
        segment_index: int,
    ) -> None:
        screen_rect = rect.move(-camera_x, -camera_y)
        previous_clip = surface.get_clip()
        surface.set_clip(screen_rect.clip(surface.get_rect()))
        row = 0
        for y in range(screen_rect.top, screen_rect.bottom, self.wall_tile.get_height()):
            column = 0
            for x in range(screen_rect.left, screen_rect.right, self.wall_tile.get_width()):
                use_hole = row > 0 and (segment_index * 3 + row + column * 2) % 7 == 3
                surface.blit(self.wall_hole_tile if use_hole else self.wall_tile, (x, y))
                column += 1
            row += 1
        surface.set_clip(previous_clip)
        pygame.draw.line(
            surface,
            (137, 125, 113),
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
            (151, 138, 122),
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
                glow.fill((42, 54, 70, 0), special_flags=pygame.BLEND_RGBA_ADD)
                glow.set_alpha(round(115 * max(0.0, pulse)))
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
