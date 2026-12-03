"""Animated player movement, physics, sliding, and collision handling."""

from enum import Enum

import pygame

from animation import AnimationController
from settings import (
    ATTACK_2_DAMAGE,
    ATTACK_3_DAMAGE,
    ATTACK_BODY_OVERLAP,
    ATTACK_COMBO_WINDOW,
    ATTACK_COOLDOWN,
    ATTACK_DAMAGE,
    ATTACK_HEIGHT,
    ATTACK_LUNGE_SPEED,
    ATTACK_RANGE,
    CROUCH_ATTACK_DAMAGE,
    CROUCH_JUMP_SCALE,
    CROUCH_WALK_SPEED,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_SPEED,
    DOUBLE_JUMP_SPEED,
    EVADE_DAMAGE_MULTIPLIER,
    FALL_DAMAGE_TIERS,
    GRAVITY,
    JUMP_ATTACK_DAMAGE,
    JUMP_SPEED,
    MAX_AIR_DASHES,
    MAX_AIR_JUMPS,
    MAX_FALL_SPEED,
    MAX_HEALTH,
    PLAYER_CROUCH_HEIGHT,
    PLAYER_HEIGHT,
    PLAYER_HURT_DURATION,
    PLAYER_HURT_KNOCKBACK_X,
    PLAYER_HURT_KNOCKBACK_Y,
    PLAYER_INVULNERABILITY_DURATION,
    PLAYER_SLIDE_HEIGHT,
    PLAYER_SPRITE_FOOT_OFFSET,
    PLAYER_WIDTH,
    SLIDE_COOLDOWN,
    SLIDE_DURATION,
    SLIDE_SPEED,
    SPRINT_SPEED,
    WALK_SPEED,
)


class PlayerState(str, Enum):
    IDLE = "IDLE"
    WALKING = "WALKING"
    RUNNING = "RUNNING"
    CROUCHING = "CROUCHING"
    JUMPING = "JUMPING"
    FALLING = "FALLING"
    SLIDING = "SLIDING"
    DASHING = "DASHING"
    ATTACKING = "ATTACKING"
    CROUCH_ATTACKING = "CROUCH_ATTACKING"
    JUMP_ATTACKING = "JUMP_ATTACKING"
    HURT = "HURT"
    DEAD = "DEAD"


STATE_ANIMATIONS = {
    PlayerState.IDLE: "idle",
    PlayerState.WALKING: "walk",
    PlayerState.RUNNING: "run",
    PlayerState.CROUCHING: "crouch",
    PlayerState.JUMPING: "jump",
    PlayerState.FALLING: "jump",
    PlayerState.SLIDING: "slide",
    PlayerState.DASHING: "slide",
    PlayerState.ATTACKING: "attack",
    PlayerState.CROUCH_ATTACKING: "crouch_attack",
    PlayerState.JUMP_ATTACKING: "jump_attack",
    PlayerState.HURT: "idle",
    PlayerState.DEAD: "death",
}


ATTACK_SPECS = {
    "attack": {"active_frames": (3,), "damage": ATTACK_DAMAGE, "lunge": True},
    "attack2": {"active_frames": (1,), "damage": ATTACK_2_DAMAGE, "lunge": True},
    "attack3": {"active_frames": (2,), "damage": ATTACK_3_DAMAGE, "lunge": True},
    "crouch_attack": {
        "active_frames": (3,),
        "damage": CROUCH_ATTACK_DAMAGE,
        "lunge": False,
    },
    "jump_attack": {
        "active_frames": (3, 7),
        "damage": JUMP_ATTACK_DAMAGE,
        "lunge": False,
    },
}


class Player(pygame.sprite.Sprite):
    """The warrior, using a stable hitbox independent from its artwork."""

    def __init__(self, spawn: tuple[int, int]) -> None:
        super().__init__()
        self.rect = pygame.Rect(*spawn, PLAYER_WIDTH, PLAYER_HEIGHT)
        self.position = pygame.Vector2(self.rect.topleft)
        self.velocity = pygame.Vector2()

        self.state = PlayerState.FALLING
        self.facing = 1
        self.grounded = False
        self.max_health = MAX_HEALTH
        self.health = MAX_HEALTH
        self.last_fall_distance = 0
        self._fall_peak_y: float | None = None
        self.sliding = False
        self.slide_time_remaining = 0.0
        self.slide_cooldown_remaining = 0.0
        self.crouching = False
        self.dashing = False
        self.dash_time_remaining = 0.0
        self.dash_cooldown_remaining = 0.0
        self.air_jumps_remaining = MAX_AIR_JUMPS
        self.air_dashes_remaining = MAX_AIR_DASHES
        self._dash_ghosts: list[tuple[pygame.Surface, pygame.Vector2, float]] = []
        self.attacking = False
        self.attack_kind = "attack"
        self.combo_step = 1
        self.combo_window_remaining = 0.0
        self._combo_buffered = False
        self._jump_second_hit_started = False
        self._finish_jump_attack_after_hit = False
        self.just_attacked = False
        self.attack_cancelled = False
        self.attack_id = 0
        self.attack_time_remaining = 0.0
        self.attack_cooldown_remaining = 0.0
        self.hurt_time_remaining = 0.0
        self.invulnerability_remaining = 0.0
        self.slow_time_remaining = 0.0
        self.slow_multiplier = 1.0
        self.last_damage_taken = 0
        self.dead = False
        self.death_time_remaining = 0.0
        self.death_animation_finished = False

        self._jump_requested = False
        self._slide_requested = False
        self._attack_requested = False
        self.animator = AnimationController()
        self.image = self.animator.frame(self.facing)

    def request_jump(self) -> None:
        self._jump_requested = True

    def request_slide(self) -> None:
        self._slide_requested = True

    def request_attack(self) -> None:
        self._attack_requested = True

    def clear_requests(self) -> None:
        self._jump_requested = False
        self._slide_requested = False
        self._attack_requested = False

    def apply_slow(self, duration: float, multiplier: float) -> None:
        """Temporarily reduce player movement speed."""
        if self.dead or self.health <= 0:
            return
        self.slow_time_remaining = max(self.slow_time_remaining, duration)
        self.slow_multiplier = min(
            self.slow_multiplier, max(0.2, min(1.0, multiplier))
        )

    def update(
        self,
        keys: pygame.key.ScancodeWrapper,
        collision_rects: list[pygame.Rect],
        dt: float,
        *,
        one_way_rects: list[pygame.Rect] | None = None,
    ) -> None:
        one_way_rects = one_way_rects or []
        self.just_attacked = False
        self.attack_cancelled = False
        if self._finish_jump_attack_after_hit:
            self._finish_jump_attack_after_hit = False
            self._finish_attack(allow_combo=False)
        was_grounded = self.grounded
        if not was_grounded:
            if self._fall_peak_y is None:
                self._fall_peak_y = float(self.rect.bottom)
            else:
                self._fall_peak_y = min(self._fall_peak_y, float(self.rect.bottom))

        self.slide_cooldown_remaining = max(
            0.0, self.slide_cooldown_remaining - dt
        )
        self.dash_cooldown_remaining = max(
            0.0, self.dash_cooldown_remaining - dt
        )
        self.attack_cooldown_remaining = max(
            0.0, self.attack_cooldown_remaining - dt
        )
        self.combo_window_remaining = max(
            0.0, self.combo_window_remaining - dt
        )
        if self.combo_window_remaining <= 0.0 and not self.attacking:
            self.combo_step = 1
        self.hurt_time_remaining = max(0.0, self.hurt_time_remaining - dt)
        self.invulnerability_remaining = max(
            0.0, self.invulnerability_remaining - dt
        )
        self.slow_time_remaining = max(0.0, self.slow_time_remaining - dt)
        if self.slow_time_remaining <= 0.0:
            self.slow_multiplier = 1.0
        self._dash_ghosts = [
            (ghost_image, pos, life - dt)
            for ghost_image, pos, life in self._dash_ghosts
            if life - dt > 0.0
        ]

        direction = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        sprinting = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        holding_crouch = bool(keys[pygame.K_c])

        if self.hurt_time_remaining > 0.0:
            self._attack_requested = False
            self._jump_requested = False
            self._slide_requested = False
        else:
            if self._slide_requested:
                if self.grounded:
                    self._try_start_slide(direction)
                else:
                    self._try_start_dash(direction)
            self._slide_requested = False

            if (
                self._jump_requested
                and self.attacking
                and not self.sliding
                and not self.dashing
            ):
                can_jump_from_attack = (
                    self.grounded
                    and (not self.crouching or self._can_stand(collision_rects))
                ) or (not self.grounded and self.air_jumps_remaining > 0)
                if can_jump_from_attack:
                    self.attack_cancelled = True
                    self._finish_attack(allow_combo=False)
                    self._attack_requested = False

            if (
                holding_crouch
                and self.grounded
                and not self.crouching
                and not self.sliding
                and not self.dashing
                and not self.attacking
            ):
                self._start_crouch()
            elif self.crouching and (
                not self.grounded
                or (not holding_crouch and not self.attacking and not self.sliding)
            ):
                self._stop_crouch(collision_rects)

            if self.sliding or self.dashing:
                self._attack_requested = False
            elif self._attack_requested:
                self._try_start_attack(holding_crouch)
        self._attack_requested = False

        if self.hurt_time_remaining > 0.0:
            self.velocity.x *= max(0.0, 1.0 - 7.0 * dt)
            self._jump_requested = False
        elif self.dashing:
            self.velocity.x = self.facing * DASH_SPEED
            self.velocity.y = 0.0
            self._jump_requested = False
        elif self.sliding:
            self.velocity.x = self.facing * SLIDE_SPEED
            self._jump_requested = False
        elif self.attacking:
            if self.attack_kind == "jump_attack":
                if direction:
                    speed = (SPRINT_SPEED if sprinting else WALK_SPEED) * self.slow_multiplier
                    self.velocity.x = direction * speed
                else:
                    self.velocity.x *= max(0.0, 1.0 - 2.0 * dt)
            elif ATTACK_SPECS[self.attack_kind]["lunge"]:
                self.velocity.x = (
                    self.facing * ATTACK_LUNGE_SPEED
                    if self.animator.frame_index <= 1
                    else 0
                )
            else:
                self.velocity.x = 0.0
            self._jump_requested = False
        elif self.crouching:
            self.velocity.x = direction * CROUCH_WALK_SPEED * self.slow_multiplier
            if direction:
                self.facing = direction
            if (
                self._jump_requested
                and self.grounded
                and self._can_stand(collision_rects)
            ):
                self._stop_crouch(collision_rects)
                self.velocity.y = -JUMP_SPEED * CROUCH_JUMP_SCALE
                self.grounded = False
                self.air_jumps_remaining = 0
        else:
            speed = (SPRINT_SPEED if sprinting else WALK_SPEED) * self.slow_multiplier
            self.velocity.x = direction * speed
            if direction:
                self.facing = direction

            if self._jump_requested:
                if self.grounded:
                    self.velocity.y = -JUMP_SPEED
                    self.grounded = False
                elif self.air_jumps_remaining > 0:
                    self.velocity.y = -DOUBLE_JUMP_SPEED
                    self.air_jumps_remaining -= 1
                    self._fall_peak_y = float(self.rect.bottom)
                    self.animator.play("jump", restart=True)
        self._jump_requested = False

        if not self.dashing:
            self.velocity.y = min(self.velocity.y + GRAVITY * dt, MAX_FALL_SPEED)
        self._move_horizontal(collision_rects, dt)
        self._move_vertical(collision_rects, one_way_rects, dt)

        if self.grounded:
            self.air_jumps_remaining = MAX_AIR_JUMPS
            self.air_dashes_remaining = MAX_AIR_DASHES

        if not self.grounded and was_grounded:
            self._fall_peak_y = float(self.rect.bottom)
        elif self.grounded and not was_grounded and self._fall_peak_y is not None:
            self._apply_fall_damage(self.rect.bottom - self._fall_peak_y)
            self._fall_peak_y = None

        if self.dashing:
            self.dash_time_remaining -= dt
            self._fall_peak_y = float(self.rect.bottom)
            if self.grounded or self.dash_time_remaining <= 0:
                self._finish_dash()
            else:
                self._record_dash_ghost()

        if self.sliding:
            self.slide_time_remaining -= dt
            if not self.grounded:
                self._finish_slide(collision_rects)
            elif self.slide_time_remaining <= 0:
                if holding_crouch:
                    self._finish_slide_to_crouch()
                elif self._can_stand(collision_rects):
                    self._finish_slide(collision_rects)
                else:
                    # Remain low if a future level contains a low ceiling.
                    self.velocity.x = 0

        if self.attacking:
            self.attack_time_remaining -= dt
            if self.attack_time_remaining <= 0:
                self._finish_attack(allow_combo=True, holding_crouch=holding_crouch)

        if self.crouching and not self.attacking and not holding_crouch:
            self._stop_crouch(collision_rects)

        self._update_state(direction, sprinting)
        self.animator.play(self._desired_animation())
        self.animator.update(dt)

        if self.attacking and self.attack_kind == "jump_attack":
            if (
                self.animator.frame_index >= 7
                and not self._jump_second_hit_started
            ):
                self._jump_second_hit_started = True
                self.attack_id += 1
                self.just_attacked = True
            if self.grounded:
                if (
                    self.animator.frame_index
                    in ATTACK_SPECS["jump_attack"]["active_frames"]
                ):
                    self._finish_jump_attack_after_hit = True
                else:
                    self._finish_attack(allow_combo=False)
                    self._update_state(direction, sprinting)
                    self.animator.play(self._desired_animation())

        self.image = self.animator.frame(self.facing)

    def _apply_fall_damage(self, distance: float) -> None:
        self.last_fall_distance = max(0, round(distance))
        damage = 0
        for minimum_distance, tier_damage in FALL_DAMAGE_TIERS:
            if distance >= minimum_distance:
                damage = tier_damage
        if damage:
            self.take_damage(damage, bypass_invulnerability=True)

    def take_damage(
        self,
        amount: int,
        *,
        knockback_direction: int = 0,
        bypass_invulnerability: bool = False,
    ) -> bool:
        if self.health <= 0 or amount <= 0:
            return False
        if self.invulnerability_remaining > 0.0 and not bypass_invulnerability:
            return False

        evading = (self.sliding or self.dashing) and not bypass_invulnerability
        applied_damage = (
            max(1, round(amount * EVADE_DAMAGE_MULTIPLIER)) if evading else amount
        )
        self.health = max(0, self.health - applied_damage)
        self.last_damage_taken = applied_damage

        if evading:
            self.invulnerability_remaining = PLAYER_INVULNERABILITY_DURATION
            return True

        if not bypass_invulnerability:
            self.invulnerability_remaining = PLAYER_INVULNERABILITY_DURATION
            self.hurt_time_remaining = PLAYER_HURT_DURATION
            if knockback_direction:
                self.velocity.x = knockback_direction * PLAYER_HURT_KNOCKBACK_X
                self.velocity.y = -PLAYER_HURT_KNOCKBACK_Y
                self.grounded = False
        return True

    def start_death(self) -> None:
        """Enter the non-looping death animation state."""
        if self.dead:
            return
        if self.attacking:
            self.attack_cancelled = True
        self.dead = True
        self.death_animation_finished = False
        self.crouching = False
        self.sliding = False
        self.dashing = False
        self.attacking = False
        self.attack_kind = "attack"
        self.combo_step = 1
        self.combo_window_remaining = 0.0
        self._combo_buffered = False
        self._jump_second_hit_started = False
        self._finish_jump_attack_after_hit = False
        self.just_attacked = False
        self.hurt_time_remaining = 0.0
        self.invulnerability_remaining = 0.0
        self.slow_time_remaining = 0.0
        self.slow_multiplier = 1.0
        self._dash_ghosts.clear()
        self.clear_requests()

        bottom = self.rect.bottom
        self.rect.size = (PLAYER_WIDTH, PLAYER_HEIGHT)
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.velocity.x = 0.0
        if self.grounded:
            self.velocity.y = 0.0

        self.state = PlayerState.DEAD
        self.animator.play("death", restart=True)
        self.death_time_remaining = self.animator.duration("death")
        self.image = self.animator.frame(self.facing)

    def update_death(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        """Play the death animation while letting an airborne body settle."""
        if not self.dead:
            return
        self.attack_cancelled = False
        if not self.grounded:
            self.velocity.y = min(self.velocity.y + GRAVITY * dt, MAX_FALL_SPEED)
            self._move_vertical(collision_rects, one_way_rects, dt)
        self.animator.play("death")
        self.animator.update(dt)
        self.image = self.animator.frame(self.facing)
        self.death_time_remaining = max(0.0, self.death_time_remaining - dt)
        if self.death_time_remaining <= 0.0:
            self.death_animation_finished = True

    def respawn(self, position: pygame.Vector2, *, restore_health: bool = False) -> None:
        if self.attacking:
            self.attack_cancelled = True
        self.dead = False
        self.death_time_remaining = 0.0
        self.death_animation_finished = False
        self.crouching = False
        self.sliding = False
        self.dashing = False
        self.attacking = False
        self.attack_kind = "attack"
        self.combo_step = 1
        self.combo_window_remaining = 0.0
        self._combo_buffered = False
        self._jump_second_hit_started = False
        self._finish_jump_attack_after_hit = False
        self.just_attacked = False
        self.rect.size = (PLAYER_WIDTH, PLAYER_HEIGHT)
        self.rect.topleft = (round(position.x), round(position.y))
        self.position.update(self.rect.topleft)
        self.velocity.update(0, 0)
        self.grounded = False
        self.slide_time_remaining = 0.0
        self.dash_time_remaining = 0.0
        self.dash_cooldown_remaining = 0.0
        self.air_jumps_remaining = MAX_AIR_JUMPS
        self.air_dashes_remaining = MAX_AIR_DASHES
        self._dash_ghosts.clear()
        self.attack_time_remaining = 0.0
        self.attack_cooldown_remaining = 0.0
        self.hurt_time_remaining = 0.0
        self.invulnerability_remaining = PLAYER_INVULNERABILITY_DURATION
        self.slow_time_remaining = 0.0
        self.slow_multiplier = 1.0
        self._fall_peak_y = None
        self.state = PlayerState.FALLING
        if restore_health:
            self.health = self.max_health

    def _start_crouch(self) -> None:
        bottom = self.rect.bottom
        self.rect.height = PLAYER_CROUCH_HEIGHT
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.crouching = True
        self.combo_step = 1
        self.combo_window_remaining = 0.0
        self.animator.play("crouch", restart=True)

    def _stop_crouch(self, collision_rects: list[pygame.Rect]) -> None:
        if not self.crouching or not self._can_stand(collision_rects):
            return
        bottom = self.rect.bottom
        self.rect.height = PLAYER_HEIGHT
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.crouching = False

    def _try_start_slide(self, direction: int = 0) -> None:
        if (
            self.sliding
            or not self.grounded
            or self.slide_cooldown_remaining > 0
        ):
            return

        if self.attacking:
            self.attack_cancelled = True
            self._finish_attack(allow_combo=False)
            if direction:
                self.facing = direction

        self.crouching = False
        bottom = self.rect.bottom
        self.rect.height = PLAYER_SLIDE_HEIGHT
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.sliding = True
        self.slide_time_remaining = SLIDE_DURATION
        self.animator.play("slide", restart=True)

    def _finish_slide_to_crouch(self) -> None:
        bottom = self.rect.bottom
        self.rect.height = PLAYER_CROUCH_HEIGHT
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.sliding = False
        self.slide_time_remaining = 0.0
        self.slide_cooldown_remaining = SLIDE_COOLDOWN
        self.crouching = True
        self.animator.play("crouch", restart=True)
        # Snap directly into the low crouch frame when transitioning from slide.
        self.animator.frame_position = float(
            self.animator.frame_count("crouch") - 1
        )

    def _try_start_dash(self, direction: int = 0) -> None:
        if (
            self.dashing
            or self.sliding
            or self.grounded
            or self.air_dashes_remaining <= 0
            or self.dash_cooldown_remaining > 0
        ):
            return

        if self.attacking:
            self.attack_cancelled = True
            self._finish_attack(allow_combo=False)

        if direction:
            self.facing = direction

        self.crouching = False
        self.dashing = True
        self.air_dashes_remaining -= 1
        self.dash_time_remaining = DASH_DURATION
        self.velocity.y = 0.0
        self._fall_peak_y = float(self.rect.bottom)
        self.animator.play("slide", restart=True)
        self._record_dash_ghost()

    def _finish_dash(self) -> None:
        self.dashing = False
        self.dash_time_remaining = 0.0
        self.dash_cooldown_remaining = DASH_COOLDOWN

    def _record_dash_ghost(self) -> None:
        ghost = self.animator.frame(self.facing).copy()
        ghost.fill((120, 175, 225, 160), special_flags=pygame.BLEND_RGBA_MULT)
        self._dash_ghosts.append(
            (ghost, pygame.Vector2(self.rect.centerx, self.rect.bottom), 0.14)
        )

    def _try_start_attack(self, holding_crouch: bool = False) -> None:
        if self.sliding or self.dashing:
            return
        if self.attacking:
            if (
                self.attack_kind in ("attack", "attack2")
                and self.grounded
                and not holding_crouch
            ):
                self._combo_buffered = True
            return
        if self.attack_cooldown_remaining > 0:
            return

        if not self.grounded:
            kind = "jump_attack"
        elif self.crouching or holding_crouch:
            if not self.crouching:
                self._start_crouch()
            kind = "crouch_attack"
        elif self.combo_step == 2 and self.combo_window_remaining > 0.0:
            kind = "attack2"
        elif self.combo_step == 3 and self.combo_window_remaining > 0.0:
            kind = "attack3"
        else:
            kind = "attack"
        self._begin_attack(kind)

    def _begin_attack(self, kind: str) -> None:
        self.attacking = True
        self.attack_kind = kind
        self.just_attacked = True
        self.attack_id += 1
        self._combo_buffered = False
        self._jump_second_hit_started = False
        self._finish_jump_attack_after_hit = False
        self.attack_time_remaining = self.animator.duration(kind)
        if kind != "jump_attack":
            self.velocity.x = 0.0
        self.animator.play(kind, restart=True)
        if kind in ("attack", "attack2", "attack3"):
            self.combo_step = {"attack": 1, "attack2": 2, "attack3": 3}[kind]
        else:
            self.combo_step = 1
            self.combo_window_remaining = 0.0

    def _finish_attack(
        self, *, allow_combo: bool = True, holding_crouch: bool = False
    ) -> None:
        finished_kind = self.attack_kind
        self.attacking = False
        self.attack_time_remaining = 0.0
        self.attack_cooldown_remaining = ATTACK_COOLDOWN
        self._finish_jump_attack_after_hit = False

        if allow_combo and self.grounded and not holding_crouch:
            if finished_kind == "attack":
                if self._combo_buffered:
                    self._begin_attack("attack2")
                    return
                self.combo_step = 2
                self.combo_window_remaining = ATTACK_COMBO_WINDOW
                return
            if finished_kind == "attack2":
                if self._combo_buffered:
                    self._begin_attack("attack3")
                    return
                self.combo_step = 3
                self.combo_window_remaining = ATTACK_COMBO_WINDOW
                return

        self._combo_buffered = False
        self.combo_step = 1
        self.combo_window_remaining = 0.0

    def _finish_slide(self, collision_rects: list[pygame.Rect]) -> None:
        if not self._can_stand(collision_rects):
            return
        bottom = self.rect.bottom
        self.rect.height = PLAYER_HEIGHT
        self.rect.bottom = bottom
        self.position.update(self.rect.topleft)
        self.sliding = False
        self.slide_time_remaining = 0.0
        self.slide_cooldown_remaining = SLIDE_COOLDOWN

    def _can_stand(self, collision_rects: list[pygame.Rect]) -> bool:
        standing_rect = pygame.Rect(
            self.rect.x,
            self.rect.bottom - PLAYER_HEIGHT,
            PLAYER_WIDTH,
            PLAYER_HEIGHT,
        )
        return not any(standing_rect.colliderect(rect) for rect in collision_rects)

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
            self.velocity.x = 0

    def _move_vertical(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        previous_bottom = self.rect.bottom
        vertical_velocity = self.velocity.y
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
            self.velocity.y = 0
            self.position.y = self.rect.y

        # Floating platforms are one-way: ignore them while rising or moving
        # sideways through them, but catch the player when their feet cross a
        # platform top while falling.
        if vertical_velocity >= 0:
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
                    self.position.y = self.rect.y
                    self.velocity.y = 0
                    self.grounded = True

    def _update_state(self, direction: int, sprinting: bool) -> None:
        if self.dead:
            self.state = PlayerState.DEAD
        elif self.attacking:
            if self.attack_kind == "crouch_attack":
                self.state = PlayerState.CROUCH_ATTACKING
            elif self.attack_kind == "jump_attack":
                self.state = PlayerState.JUMP_ATTACKING
            else:
                self.state = PlayerState.ATTACKING
        elif self.dashing:
            self.state = PlayerState.DASHING
        elif self.sliding:
            self.state = PlayerState.SLIDING
        elif self.hurt_time_remaining > 0.0:
            self.state = PlayerState.HURT
        elif self.crouching:
            self.state = PlayerState.CROUCHING
        elif not self.grounded:
            self.state = (
                PlayerState.JUMPING if self.velocity.y < 0 else PlayerState.FALLING
            )
        elif direction == 0:
            self.state = PlayerState.IDLE
        elif sprinting:
            self.state = PlayerState.RUNNING
        else:
            self.state = PlayerState.WALKING

    def _desired_animation(self) -> str:
        if self.attacking:
            return self.attack_kind
        return STATE_ANIMATIONS[self.state]

    @property
    def current_attack_damage(self) -> int:
        return int(ATTACK_SPECS[self.attack_kind]["damage"])

    @property
    def attack_hitbox(self) -> pygame.Rect | None:
        """Return the sword's attack area while an attack animation is active."""
        if not self.attacking:
            return None
        top = self.rect.centery - ATTACK_HEIGHT // 2
        if self.facing > 0:
            left = self.rect.right - ATTACK_BODY_OVERLAP
        else:
            left = self.rect.left - ATTACK_RANGE + ATTACK_BODY_OVERLAP
        return pygame.Rect(left, top, ATTACK_RANGE, ATTACK_HEIGHT)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        """Return the sword's live damage area only on active strike frames."""
        if not self.attacking:
            return None
        active_frames = ATTACK_SPECS[self.attack_kind]["active_frames"]
        if self.animator.frame_index not in active_frames:
            return None
        return self.attack_hitbox

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        for ghost, pos, life in self._dash_ghosts:
            ghost_surface = ghost.copy()
            ghost_surface.set_alpha(round(160 * (life / 0.14)))
            ghost_rect = ghost_surface.get_rect(
                midbottom=(
                    round(pos.x) - camera_x,
                    round(pos.y) - camera_y + PLAYER_SPRITE_FOOT_OFFSET,
                )
            )
            surface.blit(ghost_surface, ghost_rect)
        if (
            self.invulnerability_remaining > 0.0
            and int(self.invulnerability_remaining * 18) % 2 == 0
        ):
            return
        image = self.image
        if self.slow_time_remaining > 0.0:
            image = image.copy()
            image.fill((155, 195, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
        image_rect = image.get_rect(
            midbottom=(
                self.rect.centerx - camera_x,
                self.rect.bottom - camera_y + PLAYER_SPRITE_FOOT_OFFSET,
            )
        )
        surface.blit(image, image_rect)



