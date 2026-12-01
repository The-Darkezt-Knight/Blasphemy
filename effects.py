"""Short-lived world-space visual effects."""

from dataclasses import dataclass

import pygame


DAMAGE_NUMBER_DURATION = 0.75
DAMAGE_NUMBER_RISE_SPEED = 68.0
DAMAGE_NUMBER_DECELERATION = 42.0
DAMAGE_NUMBER_COLOR = (242, 194, 92)
DAMAGE_NUMBER_OUTLINE = (35, 22, 18)


@dataclass
class FloatingDamageNumber:
    amount: int
    position: pygame.Vector2
    color: tuple[int, int, int] = DAMAGE_NUMBER_COLOR
    velocity_y: float = -DAMAGE_NUMBER_RISE_SPEED
    age: float = 0.0

    def update(self, dt: float) -> None:
        self.age += dt
        self.position.y += self.velocity_y * dt
        self.velocity_y = min(0.0, self.velocity_y + DAMAGE_NUMBER_DECELERATION * dt)

    @property
    def alive(self) -> bool:
        return self.age < DAMAGE_NUMBER_DURATION

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        camera_x: int,
        camera_y: int,
    ) -> None:
        remaining = max(0.0, 1.0 - self.age / DAMAGE_NUMBER_DURATION)
        alpha = round(255 * remaining)
        label = font.render(str(self.amount), True, self.color)
        outline = font.render(str(self.amount), True, DAMAGE_NUMBER_OUTLINE)
        label.set_alpha(alpha)
        outline.set_alpha(alpha)
        center = (
            round(self.position.x - camera_x),
            round(self.position.y - camera_y),
        )
        rect = label.get_rect(center=center)
        for offset_x, offset_y in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            surface.blit(outline, rect.move(offset_x, offset_y))
        surface.blit(label, rect)
