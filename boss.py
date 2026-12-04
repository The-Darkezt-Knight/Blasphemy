"""King Slime mini-boss encounter triggered near the Level 1 exit."""

from pathlib import Path
import re

import pygame

from effects import AnimatedEffect, load_boss_death_frames
from settings import (
    GRAVITY,
    KING_SLIME_DAMAGE,
    KING_SLIME_DEATH_DURATION,
    KING_SLIME_HEIGHT,
    KING_SLIME_HIGH_JUMP_INTERVAL,
    KING_SLIME_HIGH_JUMP_SPEED,
    KING_SLIME_HIGH_LEAP_MAX_SPEED_X,
    KING_SLIME_HIT_FLASH_DURATION,
    KING_SLIME_INTRO_DROP_SPEED,
    KING_SLIME_INTRO_LAND_PAUSE,
    KING_SLIME_JUMP_COOLDOWN,
    KING_SLIME_MAX_HEALTH,
    KING_SLIME_MAX_LEAP_SPEED_X,
    KING_SLIME_MIN_LEAP_SPEED_X,
    KING_SLIME_SMALL_JUMP_SPEED,
    KING_SLIME_SPAWN_X,
    KING_SLIME_SPRITE_GROUND_SINK,
    KING_SLIME_SPRITE_SIZE,
    KING_SLIME_TRIGGER_X,
    KING_SLIME_WARP_DISTANCE,
    KING_SLIME_WIDTH,
    MAX_FALL_SPEED,
    PIT_DEATH_Y,
    SCREEN_WIDTH,
)


ANIMATION_FPS = 8.0
AIRBORNE_FPS = 4.5


def _load_king_slime_frames(
    root: str | Path = "animations/enemy/King slime",
) -> tuple[list[pygame.Surface], int]:
    folder = Path(root)
    pattern = re.compile(r"^King_Slime_(\d+)\.png$", re.IGNORECASE)
    numbered_paths = []
    for path in folder.glob("King_Slime_*.png"):
        match = pattern.match(path.name)
        if match:
            numbered_paths.append((int(match.group(1)), path))
    numbered_paths.sort(key=lambda item: item[0])
    if not numbered_paths:
        raise FileNotFoundError(f"No King Slime frames found in {folder.as_posix()}")

    frames = [
        pygame.transform.scale(
            pygame.image.load(path).convert_alpha(),
            KING_SLIME_SPRITE_SIZE,
        )
        for _, path in numbered_paths
    ]
    visible_bottom = max(
        frame.get_bounding_rect(min_alpha=4).bottom for frame in frames
    )
    return frames, visible_bottom


class KingSlime:
    """Terraria-inspired leaping mini-boss guarding the Level 1 exit."""

    _cached_assets: tuple[list[pygame.Surface], int] | None = None
    mob_key = "king_slime"
    name = "King Slime"
    hud_color = (66, 135, 245)
    exit_prompt = "Defeat King Slime to unlock the exit!"

    def __init__(self) -> None:
        if KingSlime._cached_assets is None:
            KingSlime._cached_assets = _load_king_slime_frames()
        self.frames, self.visible_bottom = KingSlime._cached_assets

        self.rect = pygame.Rect(0, 0, KING_SLIME_WIDTH, KING_SLIME_HEIGHT)
        self.position = pygame.Vector2()
        self.velocity = pygame.Vector2()

        self.max_health = KING_SLIME_MAX_HEALTH
        self.health = KING_SLIME_MAX_HEALTH
        self.damage = KING_SLIME_DAMAGE
        self.speed_multiplier = 1.0

        self.phase = "waiting"
        self.active = False
        self.visible = False
        self.defeated = False
        self.grounded = False
        self.landed_on_one_way = False
        self.facing = -1

        self.frame_position = 0.0
        self.jump_count = 0
        self.jump_cooldown_remaining = KING_SLIME_JUMP_COOLDOWN
        self.intro_land_pause_remaining = 0.0
        self.intro_landed = False
        self.hit_flash_remaining = 0.0
        self.death_remaining = 0.0
        self.last_hit_attack_id: int | None = None
        self.death_effect: AnimatedEffect | None = None

    def apply_dev_stats(self, stats: object) -> None:
        self.max_health = max(1, int(stats.health))
        self.health = self.max_health
        self.damage = max(1, int(stats.attack))
        self.speed_multiplier = max(0.05, float(stats.speed_multiplier))

    @property
    def is_intro_active(self) -> bool:
        return self.phase == "intro_drop"

    @property
    def is_fight_active(self) -> bool:
        return self.phase in {"intro_drop", "active", "dying"}

    @property
    def is_hud_visible(self) -> bool:
        return self.phase in {"active", "dying"}

    @property
    def contact_hitbox(self) -> pygame.Rect | None:
        return self.rect if self.phase == "active" and self.active else None

    @property
    def active_attacks(self) -> tuple[tuple[pygame.Rect, int], ...]:
        hitbox = self.contact_hitbox
        return ((hitbox, self.damage),) if hitbox is not None else ()

    @property
    def camera_shake_offset(self) -> tuple[int, int]:
        return (0, 0)

    def reset(self) -> None:
        """Reset King Slime back to untriggered state (e.g., on player death)."""
        self.health = self.max_health
        self.phase = "waiting"
        self.active = False
        self.visible = False
        self.defeated = False
        self.grounded = False
        self.landed_on_one_way = False
        self.facing = -1
        self.velocity.update(0.0, 0.0)
        self.frame_position = 0.0
        self.jump_count = 0
        self.jump_cooldown_remaining = KING_SLIME_JUMP_COOLDOWN
        self.intro_land_pause_remaining = 0.0
        self.intro_landed = False
        self.hit_flash_remaining = 0.0
        self.death_remaining = 0.0
        self.last_hit_attack_id = None
        self.death_effect = None

    def check_trigger(self, player_rect: pygame.Rect, camera_y: int) -> bool:
        """Start the sky-drop intro once the player nears the end of Level 1."""
        if self.phase != "waiting" or self.defeated:
            return False
        if player_rect.centerx < KING_SLIME_TRIGGER_X:
            return False

        self.phase = "intro_drop"
        self.active = False
        self.visible = True
        self.grounded = False
        self.landed_on_one_way = False
        self.intro_landed = False
        self.intro_land_pause_remaining = KING_SLIME_INTRO_LAND_PAUSE
        self.rect.centerx = KING_SLIME_SPAWN_X
        self.rect.bottom = min(-30, camera_y - 30)
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, KING_SLIME_INTRO_DROP_SPEED)
        self.facing = -1 if player_rect.centerx <= self.rect.centerx else 1
        return True

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.active or self.phase != "active":
            return False
        if attack_id == self.last_hit_attack_id:
            return False

        self.last_hit_attack_id = attack_id
        self.health = max(0, self.health - amount)
        self.hit_flash_remaining = KING_SLIME_HIT_FLASH_DURATION
        if self.health <= 0:
            self._begin_death()
        return True

    def _begin_death(self) -> None:
        self.phase = "dying"
        self.active = False
        self.visible = True
        self.defeated = True
        self.velocity.update(0.0, 0.0)
        self.death_remaining = KING_SLIME_DEATH_DURATION
        frames = load_boss_death_frames((240, 240))
        self.death_effect = AnimatedEffect(
            frames,
            pygame.Vector2(self.rect.centerx, self.rect.centery - 18),
            fps=len(frames) / KING_SLIME_DEATH_DURATION,
        )

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        ground_segments: list[pygame.Rect],
        camera_y: int,
        dt: float,
    ) -> None:
        if self.phase == "waiting" or self.phase == "defeated":
            return

        if self.phase == "intro_drop":
            self._update_intro_drop(collision_rects, dt)
            return

        if self.phase == "dying":
            if self.death_effect is not None:
                self.death_effect.update(dt)
            self.death_remaining = max(0.0, self.death_remaining - dt)
            if self.death_remaining <= 0.0:
                self.phase = "defeated"
                self.visible = False
                self.death_effect = None
            return

        self.hit_flash_remaining = max(0.0, self.hit_flash_remaining - dt)
        self._update_active(
            player_rect, collision_rects, one_way_rects, ground_segments, camera_y, dt
        )

    def _update_intro_drop(
        self, collision_rects: list[pygame.Rect], dt: float
    ) -> None:
        if not self.intro_landed:
            self._move_physics(
                collision_rects,
                one_way_rects=[],
                player_rect=None,
                allow_one_way=False,
                dt=dt,
            )
            if self.grounded:
                self.intro_landed = True
                self.velocity.update(0.0, 0.0)
        else:
            self.intro_land_pause_remaining -= dt
            if self.intro_land_pause_remaining <= 0.0:
                self.phase = "active"
                self.active = True
                self.jump_cooldown_remaining = 0.25

        self.frame_position = (self.frame_position + ANIMATION_FPS * dt) % len(
            self.frames
        )

    def _update_active(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        ground_segments: list[pygame.Rect],
        camera_y: int,
        dt: float,
    ) -> None:
        if (
            self.rect.top > PIT_DEATH_Y
            or abs(player_rect.centerx - self.rect.centerx) > KING_SLIME_WARP_DISTANCE
        ):
            self._warp_above_player(player_rect, ground_segments, camera_y)
            return

        if self.grounded:
            self.velocity.x = 0.0
            self.jump_cooldown_remaining = max(0.0, self.jump_cooldown_remaining - dt)
            if self.landed_on_one_way and player_rect.top > self.rect.bottom:
                # Drop through one-way platforms when the player is below.
                self.rect.y += 2
                self.position.y = float(self.rect.y)
                self.grounded = False
                self.landed_on_one_way = False
                self.velocity.y = 40.0
            elif self.jump_cooldown_remaining <= 0.0:
                self._start_jump(player_rect)

        landed = self._move_physics(
            collision_rects,
            one_way_rects=one_way_rects,
            player_rect=player_rect,
            allow_one_way=True,
            dt=dt,
        )
        if landed:
            self.velocity.x = 0.0
            self.jump_cooldown_remaining = (
                KING_SLIME_JUMP_COOLDOWN / max(0.25, self.speed_multiplier)
            )

        fps = ANIMATION_FPS if self.grounded else AIRBORNE_FPS
        self.frame_position = (self.frame_position + fps * dt) % len(self.frames)

    def _start_jump(self, player_rect: pygame.Rect) -> None:
        self.jump_count += 1
        is_high_leap = self.jump_count % KING_SLIME_HIGH_JUMP_INTERVAL == 0
        jump_vy = (
            KING_SLIME_HIGH_JUMP_SPEED if is_high_leap else KING_SLIME_SMALL_JUMP_SPEED
        )
        max_vx = (
            KING_SLIME_HIGH_LEAP_MAX_SPEED_X
            if is_high_leap
            else KING_SLIME_MAX_LEAP_SPEED_X
        ) * self.speed_multiplier
        min_vx = KING_SLIME_MIN_LEAP_SPEED_X * self.speed_multiplier

        dx = player_rect.centerx - self.rect.centerx
        self.facing = 1 if dx >= 0 else -1
        flight_time = (2.0 * jump_vy) / GRAVITY
        if abs(dx) < 28:
            vx = 0.0
        else:
            desired_speed = abs(dx) / flight_time
            clamped_speed = max(min_vx, min(desired_speed, max_vx))
            vx = self.facing * clamped_speed

        self.velocity.x = vx
        self.velocity.y = -jump_vy
        self.grounded = False
        self.landed_on_one_way = False

    def _warp_above_player(
        self,
        player_rect: pygame.Rect,
        ground_segments: list[pygame.Rect],
        camera_y: int,
    ) -> None:
        target_x = self._nearest_ground_x(player_rect.centerx, ground_segments)
        self.rect.centerx = target_x
        self.rect.bottom = min(camera_y - 40, player_rect.top - 260)
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, 220.0)
        self.grounded = False
        self.landed_on_one_way = False
        self.jump_cooldown_remaining = 0.25

    def _nearest_ground_x(
        self, desired_x: int, ground_segments: list[pygame.Rect]
    ) -> int:
        half_width = self.rect.width // 2
        best_x = desired_x
        best_distance = float("inf")
        for segment in ground_segments:
            min_x = segment.left + half_width
            max_x = segment.right - half_width
            if min_x > max_x:
                continue
            clamped_x = max(min_x, min(desired_x, max_x))
            distance = abs(clamped_x - desired_x)
            if distance < best_distance:
                best_distance = distance
                best_x = clamped_x
        return best_x

    def _move_physics(
        self,
        collision_rects: list[pygame.Rect],
        *,
        one_way_rects: list[pygame.Rect],
        player_rect: pygame.Rect | None,
        allow_one_way: bool,
        dt: float,
    ) -> bool:
        self.position.x += self.velocity.x * dt
        self.rect.x = round(self.position.x)
        for obstacle in collision_rects:
            if obstacle.bottom <= 0 or not self.rect.colliderect(obstacle):
                continue
            if self.velocity.x > 0:
                self.rect.right = obstacle.left
            elif self.velocity.x < 0:
                self.rect.left = obstacle.right
            self.position.x = float(self.rect.x)
            self.velocity.x = 0.0

        previous_bottom = self.rect.bottom
        vertical_velocity = self.velocity.y
        self.velocity.y = min(self.velocity.y + GRAVITY * dt, MAX_FALL_SPEED)
        self.position.y += self.velocity.y * dt
        self.rect.y = round(self.position.y)
        intended_bottom = self.rect.bottom
        self.grounded = False

        for obstacle in collision_rects:
            if obstacle.bottom <= 0 or not self.rect.colliderect(obstacle):
                continue
            if self.velocity.y > 0:
                self.rect.bottom = obstacle.top
                self.grounded = True
                self.landed_on_one_way = False
            elif self.velocity.y < 0:
                self.rect.top = obstacle.bottom
            self.velocity.y = 0.0
            self.position.y = float(self.rect.y)

        if allow_one_way and vertical_velocity >= 0 and player_rect is not None:
            landing_tops = [
                platform.top
                for platform in one_way_rects
                if previous_bottom <= platform.top <= intended_bottom
                and self.rect.right > platform.left
                and self.rect.left < platform.right
                and player_rect.bottom <= platform.top + 12
            ]
            if landing_tops:
                landing_top = min(landing_tops)
                if not self.grounded or landing_top < self.rect.bottom:
                    self.rect.bottom = landing_top
                    self.position.y = float(self.rect.y)
                    self.velocity.y = 0.0
                    self.grounded = True
                    self.landed_on_one_way = True

        return self.grounded and vertical_velocity > 0

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        if not self.visible:
            return
        if self.phase == "dying":
            if self.death_effect is not None:
                self.death_effect.draw(surface, camera_x, camera_y)
            return

        image = self.frames[int(self.frame_position)]
        if self.facing > 0:
            image = pygame.transform.flip(image, True, False)

        if self.hit_flash_remaining > 0.0:
            image = image.copy()
            image.fill((110, 110, 110, 0), special_flags=pygame.BLEND_RGBA_ADD)

        image_rect = image.get_rect()
        image_rect.centerx = self.rect.centerx - camera_x
        image_rect.y = (
            self.rect.bottom
            - camera_y
            + KING_SLIME_SPRITE_GROUND_SINK
            - self.visible_bottom
        )

        if image_rect.right >= 0 and image_rect.left <= SCREEN_WIDTH:
            surface.blit(image, image_rect)
