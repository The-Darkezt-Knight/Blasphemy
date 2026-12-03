"""Level 1 geometry, checkpoints, and platform rendering."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import (
    GROUND_Y,
    LEVEL_WIDTH,
    PLATFORM_EDGE_COLOR,
    PLATFORM_FILL_COLOR,
    PLAYER_HEIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


GRASS_SINK_DEPTH = 20
GRASS_FOREGROUND_HEIGHT = 32
GROUND_VISUAL_HEIGHT = 72
FLOATING_VISUAL_HEIGHT = 82
BACK_DECORATION_GROUND_SINK = 28
FRONT_DECORATION_GROUND_SINK = 20
CHECKPOINT_GLOW_DURATION = 0.65
CHECKPOINT_DARKEN_TINT = (108, 111, 118, 255)
CHECKPOINT_VISIBLE_HEIGHT = PLAYER_HEIGHT + 16
CHECKPOINT_VISIBLE_GROUND_SINK = 4
CHECKPOINT_TRIGGER_WIDTH = 160
CHECKPOINT_TRIGGER_HEIGHT = 300
EXIT_VISUAL_HEIGHT = SCREEN_HEIGHT + 80
EXIT_GROUND_SINK = 14
EXIT_DOORWAY_WORLD_X = 9240
EXIT_DOORWAY_WIDTH = 140
EXIT_DOORWAY_HEIGHT = 240
EXIT_DOORWAY_CENTER_RATIO = 0.34


@dataclass(frozen=True)
class DecorationSpec:
    asset: str
    world_x: int
    height: int
    flip: bool = False


BACK_DECORATION_SPECS = (
    DecorationSpec("stone_1", 260, 118),
    DecorationSpec("plant_3", 520, 72, True),
    DecorationSpec("stone_2", 1760, 105, True),
    DecorationSpec("plant_2", 2260, 60),
    DecorationSpec("stone_3", 3150, 125),
    DecorationSpec("plant_3", 4090, 66),
    DecorationSpec("stone_1", 4510, 108, True),
    DecorationSpec("plant_2", 5410, 62, True),
    DecorationSpec("stone_2", 5860, 96),
    DecorationSpec("plant_3", 6860, 70, True),
    DecorationSpec("stone_3", 7360, 120, True),
    DecorationSpec("plant_2", 8190, 58),
    DecorationSpec("stone_1", 8720, 100),
    DecorationSpec("plant_3", 9100, 62),
)

FRONT_DECORATION_SPECS = (
    DecorationSpec("plant_1", 420, 34),
    DecorationSpec("plant_4", 840, 44, True),
    DecorationSpec("plant_1", 1330, 38, True),
    DecorationSpec("plant_4", 1880, 40),
    DecorationSpec("plant_1", 2740, 36),
    DecorationSpec("plant_4", 3670, 38, True),
    DecorationSpec("plant_1", 4580, 36),
    DecorationSpec("plant_4", 5350, 42),
    DecorationSpec("plant_1", 5960, 34, True),
    DecorationSpec("plant_4", 6810, 40, True),
    DecorationSpec("plant_1", 7420, 36),
    DecorationSpec("plant_4", 8250, 42),
    DecorationSpec("plant_1", 8780, 34, True),
    DecorationSpec("plant_4", 9180, 38),
)


PLATFORM_SPECS = {
    "single": {
        "file": "floating_platform_single.png",
        "collision_width": 70,
        "collision_height": 22,
    },
    "medium": {
        "file": "floating_platform_medium.png",
        "collision_width": 170,
        "collision_height": 22,
    },
    "large": {
        "file": "floating_platform_large.png",
        "collision_width": 330,
        "collision_height": 24,
    },
}


FLOATING_PLATFORM_LAYOUT = [
    (640, 530, "medium"),
    (1000, 465, "medium"),
    (1490, 555, "single"),
    (2020, 540, "large"),
    (2500, 445, "medium"),
    (2985, 500, "single"),
    (3450, 530, "medium"),
    (3850, 435, "medium"),
    (4265, 490, "single"),
    (4750, 525, "large"),
    (5250, 430, "medium"),
    (5685, 500, "single"),
    (6100, 530, "medium"),
    (6520, 470, "medium"),
    (7110, 495, "single"),
    (7580, 525, "large"),
    (8070, 430, "medium"),
    (8530, 495, "single"),
    (8920, 525, "medium"),
]


class Level:
    """A multi-screen ruined-village route built in world coordinates."""

    def __init__(self) -> None:
        self.world_width = LEVEL_WIDTH
        self.ground_segments = [
            pygame.Rect(0, GROUND_Y, 1450, 300),
            pygame.Rect(1650, GROUND_Y, 1200, 300),
            pygame.Rect(3100, GROUND_Y, 1100, 300),
            pygame.Rect(4400, GROUND_Y, 1150, 300),
            pygame.Rect(5800, GROUND_Y, 1200, 300),
            pygame.Rect(7250, GROUND_Y, 1150, 300),
            pygame.Rect(8650, GROUND_Y, 950, 300),
        ]
        self.floating_platforms = [
            pygame.Rect(
                x,
                y,
                PLATFORM_SPECS[kind]["collision_width"],
                PLATFORM_SPECS[kind]["collision_height"],
            )
            for x, y, kind in FLOATING_PLATFORM_LAYOUT
        ]
        self.boundaries = [
            pygame.Rect(-40, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(LEVEL_WIDTH, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(0, -40, LEVEL_WIDTH, 40),
        ]

        self.spawn_point = pygame.Vector2(110, GROUND_Y - 72)
        self.checkpoints = [
            pygame.Vector2(110, GROUND_Y - 72),
            pygame.Vector2(3330, GROUND_Y - 72),
            pygame.Vector2(6100, GROUND_Y - 72),
        ]
        self.active_checkpoint = 0
        self.checkpoint_glow_index: int | None = None
        self.checkpoint_glow_remaining = 0.0

        root = Path("animations") / "level 1 assets"
        self.ground_image = self._load_to_height(
            root / "ground.png", GROUND_VISUAL_HEIGHT
        )
        self.floating_images = {
            kind: self._load_to_height(
                root / str(spec["file"]), FLOATING_VISUAL_HEIGHT
            )
            for kind, spec in PLATFORM_SPECS.items()
        }
        checkpoint_root = Path("animations") / "checkpoint"
        self.checkpoint_images = [
            self._load_pixel_to_height(
                checkpoint_root / f"checkpoint_{index}.png",
                CHECKPOINT_VISIBLE_HEIGHT,
            )
            for index in (1, 2)
        ]
        self.checkpoint_visible_bounds = [
            image.get_bounding_rect(min_alpha=4) for image in self.checkpoint_images
        ]
        self.dark_checkpoint_images = []
        for image in self.checkpoint_images:
            darkened = image.copy()
            darkened.fill(CHECKPOINT_DARKEN_TINT, special_flags=pygame.BLEND_RGBA_MULT)
            self.dark_checkpoint_images.append(darkened)

        self.exit_image = self._load_to_height(
            root / "level_1_exit.png", EXIT_VISUAL_HEIGHT
        )
        self.exit_image_rect = self.exit_image.get_rect()
        self.exit_image_rect.left = round(
            EXIT_DOORWAY_WORLD_X
            - self.exit_image_rect.width * EXIT_DOORWAY_CENTER_RATIO
        )
        self.exit_image_rect.bottom = GROUND_Y + EXIT_GROUND_SINK
        self.exit_rect = pygame.Rect(
            EXIT_DOORWAY_WORLD_X - EXIT_DOORWAY_WIDTH // 2,
            GROUND_Y - EXIT_DOORWAY_HEIGHT,
            EXIT_DOORWAY_WIDTH,
            EXIT_DOORWAY_HEIGHT,
        )

        decoration_names = {
            spec.asset
            for spec in BACK_DECORATION_SPECS + FRONT_DECORATION_SPECS
        }
        decoration_sources = {
            name: self._load_cropped(root / f"{name}.png")
            for name in decoration_names
        }
        self.back_decorations = self._build_decorations(
            decoration_sources,
            BACK_DECORATION_SPECS,
            tint=(150, 163, 146),
            opacity=215,
        )
        self.front_decorations = self._build_decorations(
            decoration_sources,
            FRONT_DECORATION_SPECS,
            tint=(177, 190, 165),
            opacity=235,
        )

    @staticmethod
    def _load_to_height(path: Path, target_height: int) -> pygame.Surface:
        source = pygame.image.load(path).convert_alpha()
        visible_bounds = source.get_bounding_rect(min_alpha=4)
        cropped = source.subsurface(visible_bounds).copy()
        target_width = round(cropped.get_width() * target_height / cropped.get_height())
        return pygame.transform.smoothscale(cropped, (target_width, target_height))

    @staticmethod
    def _load_pixel_to_height(path: Path, target_height: int) -> pygame.Surface:
        source = pygame.image.load(path).convert_alpha()
        visible_bounds = source.get_bounding_rect(min_alpha=4)
        cropped = source.subsurface(visible_bounds).copy()
        target_width = round(cropped.get_width() * target_height / cropped.get_height())
        return pygame.transform.scale(cropped, (target_width, target_height))

    @staticmethod
    def _load_cropped(path: Path) -> pygame.Surface:
        source = pygame.image.load(path).convert_alpha()
        visible_bounds = source.get_bounding_rect(min_alpha=4)
        return source.subsurface(visible_bounds).copy()

    @staticmethod
    def _build_decorations(
        sources: dict[str, pygame.Surface],
        specs: tuple[DecorationSpec, ...],
        *,
        tint: tuple[int, int, int],
        opacity: int,
    ) -> list[tuple[pygame.Surface, int]]:
        decorations = []
        for spec in specs:
            source = sources[spec.asset]
            width = round(source.get_width() * spec.height / source.get_height())
            image = pygame.transform.smoothscale(source, (width, spec.height))
            if spec.flip:
                image = pygame.transform.flip(image, True, False)
            image.fill((*tint, opacity), special_flags=pygame.BLEND_RGBA_MULT)
            decorations.append((image, spec.world_x))
        return decorations

    @property
    def collision_rects(self) -> list[pygame.Rect]:
        """Solid geometry that blocks movement from every direction."""
        return self.ground_segments + self.boundaries

    @property
    def one_way_platforms(self) -> list[pygame.Rect]:
        """Platforms that catch actors descending onto their top surface."""
        return self.floating_platforms

    @property
    def respawn_point(self) -> pygame.Vector2:
        return self.checkpoints[self.active_checkpoint].copy()

    def update_checkpoint(self, player_rect: pygame.Rect, dt: float) -> None:
        """Activate a relic when the player enters its nearby world-space trigger."""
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
                round(checkpoint.x) - CHECKPOINT_TRIGGER_WIDTH // 2,
                GROUND_Y - CHECKPOINT_TRIGGER_HEIGHT,
                CHECKPOINT_TRIGGER_WIDTH,
                CHECKPOINT_TRIGGER_HEIGHT,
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
        self._draw_decorations(
            surface,
            self.back_decorations,
            camera_x,
            camera_y,
            ground_sink=BACK_DECORATION_GROUND_SINK,
        )
        self._draw_decorations(
            surface,
            self.front_decorations,
            camera_x,
            camera_y,
            ground_sink=FRONT_DECORATION_GROUND_SINK,
        )
        self._draw_exit(surface, camera_x, camera_y)
        self._draw_checkpoints(surface, camera_x, camera_y)
        for platform in self.ground_segments:
            if platform.colliderect(viewport):
                self._draw_ground(surface, platform, camera_x, camera_y)

        for (_, _, kind), platform in zip(
            FLOATING_PLATFORM_LAYOUT, self.floating_platforms
        ):
            if platform.colliderect(viewport):
                self._draw_floating(surface, platform, kind, camera_x, camera_y)

    def draw_foreground(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int = 0,
        actor_rects: tuple[pygame.Rect, ...] = (),
    ) -> None:
        """Place grass over feet and platforms in front of actors below them."""
        viewport = pygame.Rect(camera_x, camera_y, SCREEN_WIDTH, SCREEN_HEIGHT)
        for platform in self.ground_segments:
            if platform.colliderect(viewport):
                self._draw_ground_art(
                    surface, platform, camera_x, camera_y, foreground_only=True
                )

        for (_, _, kind), platform in zip(
            FLOATING_PLATFORM_LAYOUT, self.floating_platforms
        ):
            if platform.colliderect(viewport):
                actor_is_behind = any(
                    actor_rect.right > platform.left
                    and actor_rect.left < platform.right
                    and actor_rect.bottom > platform.top
                    for actor_rect in actor_rects
                )
                self._draw_floating(
                    surface,
                    platform,
                    kind,
                    camera_x,
                    camera_y,
                    foreground_only=not actor_is_behind,
                )

    @staticmethod
    def _draw_decorations(
        surface: pygame.Surface,
        decorations: list[tuple[pygame.Surface, int]],
        camera_x: int,
        camera_y: int,
        *,
        ground_sink: int,
    ) -> None:
        for image, world_x in decorations:
            image_rect = image.get_rect(
                midbottom=(
                    world_x - camera_x,
                    GROUND_Y - camera_y + ground_sink,
                )
            )
            if image_rect.right >= 0 and image_rect.left <= SCREEN_WIDTH:
                surface.blit(image, image_rect)

    def _draw_ground(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        camera_y: int,
    ) -> None:
        screen_rect = platform.move(-camera_x, -camera_y)
        pygame.draw.rect(surface, PLATFORM_FILL_COLOR, screen_rect)
        pygame.draw.line(
            surface,
            PLATFORM_EDGE_COLOR,
            screen_rect.topleft,
            screen_rect.topright,
            width=4,
        )
        self._draw_ground_art(surface, platform, camera_x, camera_y)

    def _draw_ground_art(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        camera_y: int,
        *,
        foreground_only: bool = False,
    ) -> None:
        image = self.ground_image
        left = platform.left - camera_x
        top = platform.top - camera_y - GRASS_SINK_DEPTH
        clip = pygame.Rect(left, top, platform.width, image.get_height())
        previous_clip = surface.get_clip()
        surface.set_clip(clip.clip(surface.get_rect()))

        area = None
        if foreground_only:
            area = pygame.Rect(
                0,
                0,
                image.get_width(),
                min(GRASS_FOREGROUND_HEIGHT, image.get_height()),
            )
        x = left
        while x < left + platform.width:
            surface.blit(image, (x, top), area)
            x += image.get_width()
        surface.set_clip(previous_clip)

    def _draw_floating(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        kind: str,
        camera_x: int,
        camera_y: int,
        *,
        foreground_only: bool = False,
    ) -> None:
        image = self.floating_images[kind]
        image_rect = image.get_rect(
            midtop=(
                platform.centerx - camera_x,
                platform.top - camera_y - GRASS_SINK_DEPTH,
            )
        )
        area = None
        if foreground_only:
            area = pygame.Rect(
                0,
                0,
                image.get_width(),
                min(GRASS_FOREGROUND_HEIGHT, image.get_height()),
            )
        surface.blit(image, image_rect, area)

    def _draw_checkpoints(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            image_index = index - 1
            image = (
                self.checkpoint_images[image_index]
                if index <= self.active_checkpoint
                else self.dark_checkpoint_images[image_index]
            )
            visible_bounds = self.checkpoint_visible_bounds[image_index]
            image_rect = image.get_rect()
            image_rect.centerx = round(checkpoint.x - camera_x)
            image_rect.y = (
                GROUND_Y
                - camera_y
                + CHECKPOINT_VISIBLE_GROUND_SINK
                - visible_bounds.bottom
            )
            if image_rect.right < 0 or image_rect.left > SCREEN_WIDTH:
                continue

            if (
                self.checkpoint_glow_index == index
                and self.checkpoint_glow_remaining > 0.0
            ):
                elapsed = CHECKPOINT_GLOW_DURATION - self.checkpoint_glow_remaining
                pulse = math.sin(math.pi * elapsed / CHECKPOINT_GLOW_DURATION)
                glow_alpha = round(95 * max(0.0, pulse))
                glow = image.copy()
                glow.fill((42, 33, 10, 0), special_flags=pygame.BLEND_RGBA_ADD)
                glow.set_alpha(glow_alpha)
                for offset_x, offset_y in (
                    (-3, 0),
                    (3, 0),
                    (0, -3),
                    (0, 3),
                    (-2, -2),
                    (2, -2),
                    (-2, 2),
                    (2, 2),
                ):
                    surface.blit(glow, image_rect.move(offset_x, offset_y))

            surface.blit(image, image_rect)

    def _draw_exit(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        image_rect = self.exit_image_rect.move(-camera_x, -camera_y)
        if image_rect.right < 0 or image_rect.left > SCREEN_WIDTH:
            return
        surface.blit(self.exit_image, image_rect)



