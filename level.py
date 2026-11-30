"""The temporary test arena used to validate Phase 1 movement."""

import pygame

from settings import (
    PLATFORM_COLOR,
    PLATFORM_TOP_COLOR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


class Level:
    """Owns the static geometry for the movement test room."""

    def __init__(self) -> None:
        floor_height = 70
        wall_width = 40

        self.platforms = [
            pygame.Rect(0, SCREEN_HEIGHT - floor_height, SCREEN_WIDTH, floor_height),
            pygame.Rect(190, 530, 230, 28),
            pygame.Rect(510, 435, 250, 28),
            pygame.Rect(850, 535, 230, 28),
            pygame.Rect(1020, 345, 180, 28),
        ]

        # Boundary rectangles are kept outside the visible area. They stop the
        # player without adding distracting blocks to the test room.
        self.boundaries = [
            pygame.Rect(-wall_width, 0, wall_width, SCREEN_HEIGHT),
            pygame.Rect(SCREEN_WIDTH, 0, wall_width, SCREEN_HEIGHT),
            pygame.Rect(0, -wall_width, SCREEN_WIDTH, wall_width),
        ]

    @property
    def collision_rects(self) -> list[pygame.Rect]:
        return self.platforms + self.boundaries

    def draw(self, surface: pygame.Surface) -> None:
        for platform in self.platforms:
            pygame.draw.rect(surface, PLATFORM_COLOR, platform)
            pygame.draw.line(
                surface,
                PLATFORM_TOP_COLOR,
                platform.topleft,
                platform.topright,
                width=4,
            )

