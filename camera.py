"""Smoothed horizontal and limited vertical camera for side-scrolling levels."""

import pygame

from settings import (
    CAMERA_LEFT_BOUNDARY,
    CAMERA_LOWER_TRIGGER,
    CAMERA_MAX_Y,
    CAMERA_MIN_Y,
    CAMERA_RIGHT_BOUNDARY,
    CAMERA_UPPER_TRIGGER,
    CAMERA_VERTICAL_SMOOTHING,
    SCREEN_WIDTH,
)


class Camera:
    def __init__(self, world_width: int) -> None:
        self.world_width = world_width
        self.x = 0.0
        self.y = 0.0

    def update(self, target: pygame.Rect, dt: float = 1 / 60) -> None:
        screen_center_x = target.centerx - self.x
        if screen_center_x > CAMERA_RIGHT_BOUNDARY:
            self.x = target.centerx - CAMERA_RIGHT_BOUNDARY
        elif screen_center_x < CAMERA_LEFT_BOUNDARY:
            self.x = target.centerx - CAMERA_LEFT_BOUNDARY
        self.x = max(0.0, min(self.x, self.world_width - SCREEN_WIDTH))

        desired_y = 0.0
        if target.centery < CAMERA_UPPER_TRIGGER:
            desired_y = target.centery - CAMERA_UPPER_TRIGGER
        elif target.centery > CAMERA_LOWER_TRIGGER:
            desired_y = target.centery - CAMERA_LOWER_TRIGGER
        desired_y = max(CAMERA_MIN_Y, min(desired_y, CAMERA_MAX_Y))

        blend = min(1.0, CAMERA_VERTICAL_SMOOTHING * dt)
        self.y += (desired_y - self.y) * blend
        if abs(self.y) < 0.05 and desired_y == 0:
            self.y = 0.0

    def reset_vertical(self) -> None:
        self.y = 0.0

    @property
    def offset_x(self) -> int:
        return round(self.x)

    @property
    def offset_y(self) -> int:
        return round(self.y)

