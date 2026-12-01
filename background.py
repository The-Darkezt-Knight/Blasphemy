"""Parallax background assembled from the committed Level 1 artwork."""

from pathlib import Path

import pygame

from settings import SCREEN_HEIGHT, SCREEN_WIDTH


class RuinedVillageBackground:
    def __init__(self) -> None:
        root = Path("animations") / "level 1 assets"
        self.sky = pygame.transform.scale(
            pygame.image.load(root / "lvl1_sky.png").convert(),
            (SCREEN_WIDTH, SCREEN_HEIGHT),
        )
        self.mountains = self._load_scaled(root / "lvl1_mountains.png", 3)
        self.far_ruins = pygame.image.load(
            root / "lvl1_background_assets_small.png"
        ).convert_alpha()
        self.near_ruins = pygame.image.load(
            root / "lvl1_background_assets_big.png"
        ).convert_alpha()
        self.cloud = self._load_scaled(root / "lvl1_cloud.png", 3)
        self.cloud_positions = ((300, 85), (1850, 150), (3700, 70), (5700, 125))

    @staticmethod
    def _load_scaled(path: Path, scale: int) -> pygame.Surface:
        image = pygame.image.load(path).convert_alpha()
        return pygame.transform.scale(
            image, (image.get_width() * scale, image.get_height() * scale)
        )

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        surface.blit(self.sky, (0, 0))
        self._draw_wrapped(surface, self.mountains, camera_x, camera_y, 0.12, 0.18, 670)
        self._draw_clouds(surface, camera_x, camera_y)
        self._draw_wrapped(surface, self.far_ruins, camera_x, camera_y, 0.28, 0.32, 650)
        self._draw_wrapped(surface, self.near_ruins, camera_x, camera_y, 0.48, 0.55, 650)

    @staticmethod
    def _draw_wrapped(
        surface: pygame.Surface,
        image: pygame.Surface,
        camera_x: int,
        camera_y: int,
        horizontal_factor: float,
        vertical_factor: float,
        bottom: int,
    ) -> None:
        width = image.get_width()
        start_x = -round((camera_x * horizontal_factor) % width)
        y = bottom - image.get_height() - round(camera_y * vertical_factor)
        for x in range(start_x - width, SCREEN_WIDTH + width, width):
            surface.blit(image, (x, y))

    def _draw_clouds(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        wrap_width = 7200
        for world_x, y in self.cloud_positions:
            screen_x = round((world_x - camera_x * 0.18) % wrap_width) - 600
            if -self.cloud.get_width() < screen_x < SCREEN_WIDTH:
                surface.blit(self.cloud, (screen_x, y - round(camera_y * 0.08)))

