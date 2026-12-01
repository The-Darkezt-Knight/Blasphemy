"""Level 1 geometry, checkpoints, and platform rendering."""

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


PLATFORM_SPECS = {
    "single": {
        "file": "floating_platform_single.png",
        "collision_width": 110,
        "collision_height": 22,
        "visual_width": 135,
    },
    "medium": {
        "file": "floating_platform_medium.png",
        "collision_width": 240,
        "collision_height": 24,
        "visual_width": 260,
    },
    "large": {
        "file": "floating_platform_large.png",
        "collision_width": 340,
        "collision_height": 26,
        "visual_width": 360,
    },
}


FLOATING_PLATFORM_LAYOUT = [
    (620, 535, "medium"),
    (1080, 430, "medium"),
    (1495, 555, "single"),
    (2020, 520, "large"),
    (2500, 390, "medium"),
    (2920, 545, "single"),
    (3450, 510, "medium"),
    (3850, 355, "medium"),
    (4245, 540, "single"),
    (4750, 500, "large"),
    (5250, 390, "medium"),
    (5620, 550, "single"),
    (6100, 505, "medium"),
    (6600, 360, "medium"),
    (7070, 545, "single"),
    (7580, 500, "large"),
    (8070, 375, "medium"),
    (8500, 545, "single"),
    (8920, 500, "medium"),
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
        self.platforms = self.ground_segments + self.floating_platforms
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
        tile_names = ("Grass Pack 1.png", "Grass Block 2.png", "Grass Block 3.png")
        self.grass_tiles = [
            pygame.transform.scale(
                pygame.image.load(root / name).convert_alpha(), (48, 48)
            )
            for name in tile_names
        ]
        self.floating_images = {
            kind: self._load_platform_image(root, spec)
            for kind, spec in PLATFORM_SPECS.items()
        }

    @staticmethod
    def _load_platform_image(root: Path, spec: dict[str, object]) -> pygame.Surface:
        source = pygame.image.load(root / str(spec["file"])).convert_alpha()
        visible_bounds = source.get_bounding_rect(min_alpha=4)
        cropped = source.subsurface(visible_bounds).copy()
        target_width = int(spec["visual_width"])
        target_height = round(cropped.get_height() * target_width / cropped.get_width())
        return pygame.transform.smoothscale(cropped, (target_width, target_height))

    @property
    def collision_rects(self) -> list[pygame.Rect]:
        return self.platforms + self.boundaries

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
        for index, platform in enumerate(self.ground_segments):
            if platform.colliderect(viewport):
                self._draw_ground(surface, platform, camera_x, camera_y, index)

        for (x, y, kind), platform in zip(
            FLOATING_PLATFORM_LAYOUT, self.floating_platforms
        ):
            if platform.colliderect(viewport):
                self._draw_floating(surface, platform, kind, camera_x, camera_y)

        self._draw_checkpoints(surface, camera_x, camera_y)
        self._draw_exit(surface, camera_x, camera_y)

    def _draw_ground(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        camera_y: int,
        platform_index: int,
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
        first_tile_x = (platform.left // 48) * 48
        for world_x in range(first_tile_x, platform.right, 48):
            screen_x = world_x - camera_x
            if -48 < screen_x < SCREEN_WIDTH:
                tile_index = (world_x // 48 + platform_index) % len(self.grass_tiles)
                surface.blit(
                    self.grass_tiles[tile_index],
                    (screen_x, platform.top - camera_y - 2),
                )

    def _draw_floating(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        kind: str,
        camera_x: int,
        camera_y: int,
    ) -> None:
        image = self.floating_images[kind]
        image_rect = image.get_rect(
            midtop=(platform.centerx - camera_x, platform.top - camera_y)
        )
        surface.blit(image, image_rect)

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

