"""Training dummy entity with lightweight animation loading and gravity."""

from pathlib import Path
import re

import pygame

from settings import (
    DUMMY_HEIGHT,
    DUMMY_SPAWN_OFFSET,
    DUMMY_SPRITE_FOOT_OFFSET,
    DUMMY_SPRITE_SIZE,
    DUMMY_WIDTH,
    GRAVITY,
    MAX_FALL_SPEED,
    PIT_DEATH_Y,
    SCREEN_WIDTH,
)


IDLE_FPS = 6.0
HIT_FPS = 14.0


def _frame_number(path: Path) -> int:
    match = re.search(r"_(\d+)\.png$", path.name, flags=re.IGNORECASE)
    if match is None:
        raise ValueError(f"Dummy frame has no numeric suffix: {path}")
    return int(match.group(1))


def load_dummy_frames(root: str | Path = "animations/dummy") -> dict[str, list[pygame.Surface]]:
    """Load and scale the dummy's idle and hit PNG sequences."""
    base = Path(root)
    folders = {
        "idle": ("dummy_idle", "dummy_idle"),
        "hit": ("dummy_hit", "dummy_hit"),
    }
    animations: dict[str, list[pygame.Surface]] = {}
    for state, (subfolder, prefix) in folders.items():
        folder = base / subfolder
        paths = sorted(folder.glob(f"{prefix}_*.png"), key=_frame_number)
        if not paths:
            raise FileNotFoundError(
                f"No frames found for '{prefix}' in {folder.as_posix()}"
            )
        animations[state] = [
            pygame.transform.scale(
                pygame.image.load(path).convert_alpha(),
                (DUMMY_SPRITE_SIZE, DUMMY_SPRITE_SIZE),
            )
            for path in paths
        ]
    return animations


class TrainingDummy:
    """Pass-through training dummy with gravity, toggle spawning, and hit recoil."""

    def __init__(self, root: str | Path = "animations/dummy") -> None:
        self.frames = load_dummy_frames(root)
        self.rect = pygame.Rect(0, 0, DUMMY_WIDTH, DUMMY_HEIGHT)
        self.position = pygame.Vector2()
        self.velocity = pygame.Vector2()

        self.active = False
        self.grounded = False
        self.state = "idle"
        self.frame_position = 0.0
        self.hit_flip = False
        self.last_hit_attack_id: int | None = None
        self.total_damage_taken = 0

    def toggle(
        self,
        player_rect: pygame.Rect,
        player_facing: int,
        world_width: int,
    ) -> None:
        """Spawn the dummy ahead of the player, or hide it if already active."""
        if self.active:
            self.active = False
            return

        half_width = self.rect.width // 2
        spawn_centerx = player_rect.centerx + player_facing * DUMMY_SPAWN_OFFSET
        spawn_centerx = max(half_width, min(spawn_centerx, world_width - half_width))

        self.rect.midbottom = (spawn_centerx, player_rect.bottom)
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, 0.0)
        self.grounded = False
        self.state = "idle"
        self.frame_position = 0.0
        self.hit_flip = False
        self.last_hit_attack_id = None
        self.active = True

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        """Apply one hit per attack_id and trigger hit recoil away from the strike."""
        if not self.active or attack_id == self.last_hit_attack_id:
            return False

        self.last_hit_attack_id = attack_id
        self.total_damage_taken += amount
        self.state = "hit"
        self.frame_position = 0.0
        self.hit_flip = strike_direction < 0
        return True

    def update(
        self,
        collision_rects: list[pygame.Rect],
        dt: float,
        *,
        one_way_rects: list[pygame.Rect] | None = None,
    ) -> None:
        if not self.active:
            return

        self._apply_gravity(collision_rects, one_way_rects or [], dt)
        if self.rect.top > PIT_DEATH_Y:
            self.active = False
            return

        self._update_animation(dt)

    def _apply_gravity(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        previous_bottom = self.rect.bottom
        self.velocity.y = min(self.velocity.y + GRAVITY * dt, MAX_FALL_SPEED)
        self.position.y += self.velocity.y * dt
        self.rect.y = round(self.position.y)
        intended_bottom = self.rect.bottom
        self.grounded = False

        for obstacle in collision_rects:
            if not self.rect.colliderect(obstacle):
                continue
            if self.velocity.y > 0:
                self.rect.bottom = obstacle.top
                self.grounded = True
            elif self.velocity.y < 0:
                self.rect.top = obstacle.bottom
            self.velocity.y = 0.0
            self.position.y = float(self.rect.y)

        landing_tops = [
            platform.top
            for platform in one_way_rects
            if previous_bottom <= platform.top <= intended_bottom
            and self.rect.right > platform.left
            and self.rect.left < platform.right
        ]
        if landing_tops:
            landing_top = min(landing_tops)
            if not self.grounded or landing_top < self.rect.bottom:
                self.rect.bottom = landing_top
                self.position.y = float(self.rect.y)
                self.velocity.y = 0.0
                self.grounded = True

    def _update_animation(self, dt: float) -> None:
        frames = self.frames[self.state]
        if self.state == "hit":
            self.frame_position += HIT_FPS * dt
            if self.frame_position >= len(frames):
                self.state = "idle"
                self.frame_position = 0.0
                self.hit_flip = False
        else:
            self.frame_position = (self.frame_position + IDLE_FPS * dt) % len(frames)

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        if not self.active:
            return

        frame = self.frames[self.state][int(self.frame_position)]
        if self.state == "hit" and self.hit_flip:
            frame = pygame.transform.flip(frame, True, False)

        image_rect = frame.get_rect(
            midbottom=(
                self.rect.centerx - camera_x,
                self.rect.bottom - camera_y + DUMMY_SPRITE_FOOT_OFFSET,
            )
        )
        if image_rect.right >= 0 and image_rect.left <= SCREEN_WIDTH:
            surface.blit(frame, image_rect)
