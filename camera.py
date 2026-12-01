"""Horizontal dead-zone camera for side-scrolling levels."""

import pygame

from settings import CAMERA_LEFT_BOUNDARY, CAMERA_RIGHT_BOUNDARY, SCREEN_WIDTH


class Camera:
    def __init__(self, world_width: int) -> None:
        self.world_width = world_width
        self.x = 0.0

    def update(self, target: pygame.Rect) -> None:
        screen_center_x = target.centerx - self.x
        if screen_center_x > CAMERA_RIGHT_BOUNDARY:
            self.x = target.centerx - CAMERA_RIGHT_BOUNDARY
        elif screen_center_x < CAMERA_LEFT_BOUNDARY:
            self.x = target.centerx - CAMERA_LEFT_BOUNDARY
        self.x = max(0.0, min(self.x, self.world_width - SCREEN_WIDTH))

    @property
    def offset_x(self) -> int:
        return round(self.x)

