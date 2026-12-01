"""Level 1 geometry, checkpoints, and platform rendering."""

from dataclasses import dataclass
from pathlib import Path

import pygame

from settings import (
    CHECKPOINT_COLOR,
    EXIT_COLOR,
    GROUND_Y,
    LEVEL_WIDTH,
    PLATFORM_EDGE_COLOR,
    PLATFORM_FILL_COLOR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


GRASS_SINK_DEPTH = 14
GRASS_FOREGROUND_HEIGHT = 19
GROUND_VISUAL_HEIGHT = 72
FLOATING_VISUAL_HEIGHT = 82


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
        self.exit_rect = pygame.Rect(9360, GROUND_Y - 150, 100, 150)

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
        """Floating platforms that only catch a player falling onto their top."""
        return self.floating_platforms

    @property
    def respawn_point(self) -> pygame.Vector2:
        return self.checkpoints[self.active_checkpoint].copy()

    def update_checkpoint(self, player_rect: pygame.Rect) -> None:
        for index, checkpoint in enumerate(self.checkpoints):
            if index > self.active_checkpoint and player_rect.centerx >= checkpoint.x:
                self.active_checkpoint = index

    def reached_exit(self, player_rect: pygame.Rect) -> bool:
        return player_rect.colliderect(self.exit_rect)

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int = 0) -> None:
        viewport = pygame.Rect(camera_x, camera_y, SCREEN_WIDTH, SCREEN_HEIGHT)
        self._draw_decorations(
            surface, self.back_decorations, camera_x, camera_y, ground_sink=10
        )
        for platform in self.ground_segments:
            if platform.colliderect(viewport):
                self._draw_ground(surface, platform, camera_x, camera_y)

        for (_, _, kind), platform in zip(
            FLOATING_PLATFORM_LAYOUT, self.floating_platforms
        ):
            if platform.colliderect(viewport):
                self._draw_floating(surface, platform, kind, camera_x, camera_y)

        self._draw_checkpoints(surface, camera_x, camera_y)
        self._draw_exit(surface, camera_x, camera_y)

    def draw_foreground(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int = 0,
        player_rect: pygame.Rect | None = None,
    ) -> None:
        """Place grass over grounded feet and hide upward platform traversal."""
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
                player_is_behind = bool(
                    player_rect
                    and player_rect.right > platform.left
                    and player_rect.left < platform.right
                    and player_rect.bottom > platform.top
                )
                self._draw_floating(
                    surface,
                    platform,
                    kind,
                    camera_x,
                    camera_y,
                    foreground_only=not player_is_behind,
                )

        self._draw_decorations(
            surface, self.front_decorations, camera_x, camera_y, ground_sink=7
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
            x = round(checkpoint.x - camera_x)
            if -50 < x < SCREEN_WIDTH + 50:
                color = (
                    CHECKPOINT_COLOR
                    if index <= self.active_checkpoint
                    else (92, 92, 87)
                )
                ground_y = GROUND_Y - camera_y
                pygame.draw.line(surface, color, (x, ground_y), (x, ground_y - 92), 5)
                pygame.draw.polygon(
                    surface,
                    color,
                    (
                        (x + 3, ground_y - 90),
                        (x + 48, ground_y - 73),
                        (x + 3, ground_y - 56),
                    ),
                )

    def _draw_exit(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        rect = self.exit_rect.move(-camera_x, -camera_y)
        if rect.right < 0 or rect.left > SCREEN_WIDTH:
            return
        pygame.draw.rect(surface, EXIT_COLOR, rect, width=5, border_radius=28)
        inner = rect.inflate(-30, -28)
        pygame.draw.rect(surface, (19, 23, 25), inner, border_radius=20)


