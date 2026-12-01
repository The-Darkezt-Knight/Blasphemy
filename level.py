"""Level 1 geometry, checkpoints, and temporary platform rendering."""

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
            pygame.Rect(620, 535, 280, 36),
            pygame.Rect(1080, 430, 260, 36),
            pygame.Rect(1410, 555, 270, 36),
            pygame.Rect(2020, 520, 300, 36),
            pygame.Rect(2500, 390, 260, 36),
            pygame.Rect(2850, 545, 300, 36),
            pygame.Rect(3450, 510, 280, 36),
            pygame.Rect(3850, 355, 250, 36),
            pygame.Rect(4170, 540, 270, 36),
            pygame.Rect(4750, 500, 320, 36),
            pygame.Rect(5250, 390, 240, 36),
            pygame.Rect(5500, 550, 340, 36),
            pygame.Rect(6100, 505, 280, 36),
            pygame.Rect(6600, 360, 260, 36),
            pygame.Rect(6970, 545, 310, 36),
            pygame.Rect(7580, 500, 300, 36),
            pygame.Rect(8070, 375, 260, 36),
            pygame.Rect(8370, 545, 310, 36),
            pygame.Rect(8920, 500, 280, 36),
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

    def draw(self, surface: pygame.Surface, camera_x: int) -> None:
        viewport = pygame.Rect(camera_x, 0, SCREEN_WIDTH, SCREEN_HEIGHT)
        for index, platform in enumerate(self.platforms):
            if platform.colliderect(viewport):
                self._draw_platform(surface, platform, camera_x, index)
        self._draw_checkpoints(surface, camera_x)
        self._draw_exit(surface, camera_x)

    def _draw_platform(
        self,
        surface: pygame.Surface,
        platform: pygame.Rect,
        camera_x: int,
        platform_index: int,
    ) -> None:
        screen_rect = platform.move(-camera_x, 0)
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
                surface.blit(self.grass_tiles[tile_index], (screen_x, platform.top - 2))
        for world_x in range(platform.left + 96, platform.right, 144):
            screen_x = world_x - camera_x
            pygame.draw.line(
                surface,
                PLATFORM_EDGE_COLOR,
                (screen_x, platform.top + 18),
                (screen_x - 8, min(platform.bottom, platform.top + 48)),
                width=2,
            )

    def _draw_checkpoints(self, surface: pygame.Surface, camera_x: int) -> None:
        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            x = round(checkpoint.x - camera_x)
            if -50 < x < SCREEN_WIDTH + 50:
                color = CHECKPOINT_COLOR if index <= self.active_checkpoint else (92, 92, 87)
                pygame.draw.line(surface, color, (x, GROUND_Y), (x, GROUND_Y - 92), 5)
                pygame.draw.polygon(
                    surface,
                    color,
                    ((x + 3, GROUND_Y - 90), (x + 48, GROUND_Y - 73), (x + 3, GROUND_Y - 56)),
                )

    def _draw_exit(self, surface: pygame.Surface, camera_x: int) -> None:
        rect = self.exit_rect.move(-camera_x, 0)
        if rect.right < 0 or rect.left > SCREEN_WIDTH:
            return
        pygame.draw.rect(surface, EXIT_COLOR, rect, width=5, border_radius=28)
        inner = rect.inflate(-30, -28)
        pygame.draw.rect(surface, (19, 23, 25), inner, border_radius=20)

