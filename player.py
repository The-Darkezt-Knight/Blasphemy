"""Player movement, state tracking, physics, and collision handling."""

from enum import Enum

import pygame

from settings import (
    GRAVITY,
    JUMP_SPEED,
    MAX_FALL_SPEED,
    PLAYER_ACCENT_COLOR,
    PLAYER_COLOR,
    PLAYER_HEIGHT,
    PLAYER_WIDTH,
    SPRINT_SPEED,
    WALK_SPEED,
)


class PlayerState(str, Enum):
    IDLE = "IDLE"
    WALKING = "WALKING"
    RUNNING = "RUNNING"
    JUMPING = "JUMPING"
    FALLING = "FALLING"


class Player(pygame.sprite.Sprite):
    """A temporary rectangular warrior with platforming physics."""

    def __init__(self, spawn: tuple[int, int]) -> None:
        super().__init__()
        self.image = pygame.Surface((PLAYER_WIDTH, PLAYER_HEIGHT), pygame.SRCALPHA)
        self.rect = self.image.get_rect(topleft=spawn)

        self.position = pygame.Vector2(self.rect.topleft)
        self.velocity = pygame.Vector2()
        self.state = PlayerState.FALLING
        self.facing = 1
        self.grounded = False
        self._jump_requested = False
        self._draw_placeholder()

    def _draw_placeholder(self) -> None:
        """Draw a readable warrior placeholder until sprite art is added."""
        self.image.fill((0, 0, 0, 0))
        body = pygame.Rect(6, 14, PLAYER_WIDTH - 12, PLAYER_HEIGHT - 14)
        pygame.draw.rect(self.image, PLAYER_COLOR, body, border_radius=6)
        pygame.draw.circle(self.image, PLAYER_ACCENT_COLOR, (PLAYER_WIDTH // 2, 12), 11)

        # A short gold line shows which direction the player is facing.
        eye_x = PLAYER_WIDTH // 2 + (5 * self.facing)
        pygame.draw.line(self.image, PLAYER_ACCENT_COLOR, (eye_x, 28), (eye_x, 48), 3)

    def request_jump(self) -> None:
        """Queue one jump; it is accepted only if the player is grounded."""
        self._jump_requested = True

    def update(
        self,
        keys: pygame.key.ScancodeWrapper,
        collision_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        direction = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        sprinting = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])

        speed = SPRINT_SPEED if sprinting else WALK_SPEED
        self.velocity.x = direction * speed

        if direction and direction != self.facing:
            self.facing = direction
            self._draw_placeholder()

        if self._jump_requested and self.grounded:
            self.velocity.y = -JUMP_SPEED
            self.grounded = False
        self._jump_requested = False

        self.velocity.y = min(self.velocity.y + GRAVITY * dt, MAX_FALL_SPEED)

        self._move_horizontal(collision_rects, dt)
        self._move_vertical(collision_rects, dt)
        self._update_state(direction, sprinting)

    def _move_horizontal(self, collision_rects: list[pygame.Rect], dt: float) -> None:
        self.position.x += self.velocity.x * dt
        self.rect.x = round(self.position.x)

        for obstacle in collision_rects:
            if not self.rect.colliderect(obstacle):
                continue
            if self.velocity.x > 0:
                self.rect.right = obstacle.left
            elif self.velocity.x < 0:
                self.rect.left = obstacle.right
            self.position.x = self.rect.x

    def _move_vertical(self, collision_rects: list[pygame.Rect], dt: float) -> None:
        self.position.y += self.velocity.y * dt
        self.rect.y = round(self.position.y)
        self.grounded = False

        for obstacle in collision_rects:
            if not self.rect.colliderect(obstacle):
                continue
            if self.velocity.y > 0:
                self.rect.bottom = obstacle.top
                self.grounded = True
            elif self.velocity.y < 0:
                self.rect.top = obstacle.bottom
            self.velocity.y = 0
            self.position.y = self.rect.y

    def _update_state(self, direction: int, sprinting: bool) -> None:
        if not self.grounded:
            self.state = (
                PlayerState.JUMPING if self.velocity.y < 0 else PlayerState.FALLING
            )
        elif direction == 0:
            self.state = PlayerState.IDLE
        elif sprinting:
            self.state = PlayerState.RUNNING
        else:
            self.state = PlayerState.WALKING

