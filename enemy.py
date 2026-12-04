"""Reusable enemy behavior plus the Level 1 Toad and Slime enemies."""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any

import pygame

from settings import (
    ENEMY_KNOCKBACK_SPEED,
    ENEMY_RESPAWN_DELAY,
    GRAVITY,
    GROUND_Y,
    MAX_FALL_SPEED,
    PIT_DEATH_Y,
    SCREEN_WIDTH,
    SLIME_BLUE_SLOW_DURATION,
    SLIME_BLUE_SLOW_MULTIPLIER,
    SLIME_CHASE_JUMP_SPEED,
    SLIME_DAMAGE,
    SLIME_DETECTION_RANGE,
    SLIME_GREEN_CHASE_JUMP_SPEED,
    SLIME_GREEN_JUMP_COOLDOWN,
    SLIME_GREEN_PATROL_JUMP_SPEED,
    SLIME_GREEN_SLICK_DECAY,
    SLIME_HEIGHT,
    SLIME_JUMP_COOLDOWN,
    SLIME_JUMP_SPEED,
    SLIME_MAX_HEALTH,
    SLIME_PATROL_JUMP_SPEED,
    SLIME_RED_DAMAGE,
    SLIME_SPRITE_GROUND_SINK,
    SLIME_SPRITE_SIZE,
    SLIME_WIDTH,
    TOAD_ATTACK_ACTIVE_FRAMES,
    TOAD_ATTACK_COOLDOWN,
    TOAD_ATTACK_HITBOX_SIZE,
    TOAD_ATTACK_RANGE,
    TOAD_CHASE_SPEED,
    TOAD_DAMAGE,
    TOAD_DETECTION_RANGE,
    TOAD_HEIGHT,
    TOAD_MAX_HEALTH,
    TOAD_PATROL_SPEED,
    TOAD_SPRITE_GROUND_SINK,
    TOAD_SPRITE_SIZE,
    TOAD_WIDTH,
)


@dataclass(frozen=True)
class EnemyAnimationSpec:
    fps: float
    loop: bool = True


class EnemyAnimator:
    """Small state-based animation controller shared by enemies."""

    def __init__(
        self,
        animations: dict[str, list[pygame.Surface]],
        specs: dict[str, EnemyAnimationSpec],
        initial: str,
    ) -> None:
        self.animations = animations
        self.specs = specs
        self.current = initial
        self.frame_position = 0.0
        self.visible_bottom = max(
            frame.get_bounding_rect(min_alpha=4).bottom
            for frames in animations.values()
            for frame in frames
        )

    def play(self, name: str, *, restart: bool = False) -> None:
        if name != self.current or restart:
            self.current = name
            self.frame_position = 0.0

    def update(self, dt: float) -> bool:
        frames = self.animations[self.current]
        spec = self.specs[self.current]
        self.frame_position += spec.fps * dt
        if spec.loop:
            self.frame_position %= len(frames)
            return False
        if self.frame_position >= len(frames):
            self.frame_position = float(len(frames) - 1)
            return True
        return False

    @property
    def frame_index(self) -> int:
        return int(self.frame_position)

    def frame(self, facing: int) -> pygame.Surface:
        image = self.animations[self.current][self.frame_index]
        return pygame.transform.flip(image, True, False) if facing < 0 else image


def _numbered_frames(
    folder: Path,
    prefix: str,
    target_size: tuple[int, int],
) -> list[pygame.Surface]:
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)\.png$", re.IGNORECASE)
    paths = []
    for path in folder.glob(f"{prefix}_*.png"):
        match = pattern.match(path.name)
        if match:
            paths.append((int(match.group(1)), path))
    paths.sort(key=lambda item: item[0])
    if not paths:
        raise FileNotFoundError(f"No frames found for {prefix} in {folder}")
    return [
        pygame.transform.scale(
            pygame.image.load(path).convert_alpha(),
            target_size,
        )
        for _, path in paths
    ]


def _sheet_frames(
    path: Path,
    frame_size: tuple[int, int],
    target_size: tuple[int, int],
) -> list[pygame.Surface]:
    sheet = pygame.image.load(path).convert_alpha()
    frame_width, frame_height = frame_size
    if sheet.get_height() != frame_height or sheet.get_width() % frame_width:
        raise ValueError(
            f"Unexpected sprite sheet size {sheet.get_size()} for {path.as_posix()}"
        )
    return [
        pygame.transform.scale(
            sheet.subsurface(
                pygame.Rect(x, 0, frame_width, frame_height)
            ).copy(),
            target_size,
        )
        for x in range(0, sheet.get_width(), frame_width)
    ]


class Enemy:
    """Shared health, respawning, collision, drawing, and hit reaction behavior."""

    mob_key = ""
    projectile_explodes_on_hit = False

    def __init__(
        self,
        spawn: tuple[int, int],
        patrol_bounds: tuple[int, int],
        *,
        size: tuple[int, int],
        sprite_ground_sink: int,
        max_health: int,
        damage: int,
        animator: EnemyAnimator,
    ) -> None:
        self.spawn = pygame.Vector2(spawn)
        self.patrol_left, self.patrol_right = patrol_bounds
        self.rect = pygame.Rect(*spawn, *size)
        self.position = pygame.Vector2(self.rect.topleft)
        self.velocity = pygame.Vector2()
        self.sprite_ground_sink = sprite_ground_sink
        self.max_health = max_health
        self.health = max_health
        self.base_damage = damage
        self.damage = damage
        self.damage_multiplier = 1.0
        self.speed_multiplier = 1.0
        self.animator = animator
        self.facing = -1
        self.grounded = False
        self.active = True
        self.visible = True
        self.state = "idle"
        self.last_hit_attack_id: int | None = None
        self.respawn_delay = ENEMY_RESPAWN_DELAY
        self.respawn_elapsed = 0.0
        self._pending_sfx: list[tuple[str, str]] = []

    def consume_sfx_events(self) -> list[tuple[str, str]]:
        events = list(self._pending_sfx)
        self._pending_sfx.clear()
        return events

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.active or attack_id == self.last_hit_attack_id:
            return False
        self.last_hit_attack_id = attack_id
        self.health = max(0, self.health - amount)
        self.velocity.x = strike_direction * ENEMY_KNOCKBACK_SPEED
        if self.health <= 0:
            self._die()
        else:
            self.state = "hurt"
            self.animator.play("hurt", restart=True)
        return True

    def _die(self) -> None:
        self.active = False
        self.visible = True
        self.state = "death"
        self.respawn_elapsed = 0.0
        self.velocity.x = 0.0
        self.animator.play("death", restart=True)

    def reset(self) -> None:
        self.rect.topleft = (round(self.spawn.x), round(self.spawn.y))
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, 0.0)
        self.health = self.max_health
        self.damage = self.scaled_damage(self.base_damage)
        self.facing = -1
        self.grounded = False
        self.active = True
        self.visible = True
        self.state = "idle"
        self.last_hit_attack_id = None
        self.respawn_elapsed = 0.0
        self._pending_sfx.clear()
        self.animator.play("idle", restart=True)
        self._reset_behavior()

    def scaled_damage(self, base_amount: int) -> int:
        return max(1, round(base_amount * self.damage_multiplier))

    def apply_damage_multiplier(self, multiplier: float) -> None:
        self.damage_multiplier = multiplier
        self.damage = self.scaled_damage(self.base_damage)

    def apply_dev_stats(self, stats: Any) -> None:
        self.max_health = max(1, int(stats.health))
        self.health = self.max_health
        self.apply_damage_multiplier(self.damage_multiplier * stats.attack_multiplier)
        self.speed_multiplier = max(0.05, float(stats.speed_multiplier))

    def _reset_behavior(self) -> None:
        pass

    def _update_dead(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        self.respawn_elapsed += dt
        if self.visible:
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.visible = False
        if self.respawn_elapsed >= self.respawn_delay:
            self.reset()

    def _move_physics(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> bool:
        self.position.x += self.velocity.x * dt
        self.rect.x = round(self.position.x)
        for obstacle in collision_rects:
            if not self.rect.colliderect(obstacle):
                continue
            if self.velocity.x > 0:
                self.rect.right = obstacle.left
            elif self.velocity.x < 0:
                self.rect.left = obstacle.right
            self.position.x = float(self.rect.x)
            self.velocity.x = 0.0

        if self.rect.left < self.patrol_left:
            self.rect.left = self.patrol_left
            self.position.x = float(self.rect.x)
            self.velocity.x = max(0.0, self.velocity.x)
        elif self.rect.right > self.patrol_right:
            self.rect.right = self.patrol_right
            self.position.x = float(self.rect.x)
            self.velocity.x = min(0.0, self.velocity.x)

        previous_bottom = self.rect.bottom
        vertical_velocity = self.velocity.y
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
                    self.position.y = float(self.rect.y)
                    self.velocity.y = 0.0
                    self.grounded = True

        if self.rect.top > PIT_DEATH_Y and self.active:
            self.health = 0
            self._die()
        return self.grounded and vertical_velocity > 0

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        return None

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        """Return active attacks as (hitbox, damage, source_kind) tuples."""
        hitbox = self.active_attack_hitbox
        if hitbox is None:
            return []
        return [(hitbox, self.damage, "body")]

    def consume_active_attack(self) -> None:
        """Remove a disposable attack after it connects, when applicable."""
        return

    def consume_active_attack_kind(self, kind: str) -> None:
        """Consume a specific attack kind ('body' or 'projectile')."""
        self.consume_active_attack()

    def on_hit_player(self, player: Any) -> None:
        """Apply any secondary status effect when an attack connects."""
        return

    def draw(
        self,
        surface: pygame.Surface,
        camera_x: int = 0,
        camera_y: int = 0,
    ) -> None:
        if not self.visible:
            return
        image = self.animator.frame(self.facing)
        if self.state == "hurt" and self.animator.frame_index == 0:
            image = image.copy()
            image.fill((72, 72, 72, 0), special_flags=pygame.BLEND_RGBA_ADD)
        image_rect = image.get_rect()
        image_rect.centerx = self.rect.centerx - camera_x
        image_rect.y = (
            self.rect.bottom
            - camera_y
            + self.sprite_ground_sink
            - self.animator.visible_bottom
        )
        if image_rect.right >= 0 and image_rect.left <= SCREEN_WIDTH:
            surface.blit(image, image_rect)


class Toad(Enemy):
    """Ground enemy that patrols, chases, and performs a short melee combo."""

    mob_key = "toad"
    _animation_cache: dict[str, list[pygame.Surface]] | None = None

    SPECS = {
        "idle": EnemyAnimationSpec(6.0),
        "walk": EnemyAnimationSpec(9.0),
        "attack": EnemyAnimationSpec(14.0, loop=False),
        "hurt": EnemyAnimationSpec(15.0, loop=False),
        "death": EnemyAnimationSpec(11.0, loop=False),
    }

    def __init__(
        self,
        spawn: tuple[int, int],
        patrol_bounds: tuple[int, int],
    ) -> None:
        if Toad._animation_cache is None:
            root = Path("animations/enemy/Toad")
            Toad._animation_cache = {
                "idle": _numbered_frames(
                    root / "idle", "Toad_Idle", TOAD_SPRITE_SIZE
                ),
                "walk": _numbered_frames(
                    root / "walk", "Toad_Walk", TOAD_SPRITE_SIZE
                ),
                "attack": _numbered_frames(
                    root / "attack", "Toad_Attack", TOAD_SPRITE_SIZE
                ),
                "hurt": _numbered_frames(
                    root / "damaged", "Toad_Damage", TOAD_SPRITE_SIZE
                ),
                "death": _numbered_frames(
                    root / "death", "Toad_Death", TOAD_SPRITE_SIZE
                ),
            }
        animations = Toad._animation_cache
        super().__init__(
            spawn,
            patrol_bounds,
            size=(TOAD_WIDTH, TOAD_HEIGHT),
            sprite_ground_sink=TOAD_SPRITE_GROUND_SINK,
            max_health=TOAD_MAX_HEALTH,
            damage=TOAD_DAMAGE,
            animator=EnemyAnimator(animations, self.SPECS, "idle"),
        )
        self.attack_cooldown_remaining = 0.0
        self._attack_sfx_played = False

    def _reset_behavior(self) -> None:
        self.attack_cooldown_remaining = 0.0
        self._attack_sfx_played = False

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if not self.active:
            self._update_dead(collision_rects, one_way_rects, dt)
            return

        self.attack_cooldown_remaining = max(
            0.0, self.attack_cooldown_remaining - dt
        )
        if self.state == "hurt":
            self.velocity.x *= max(0.0, 1.0 - 6.0 * dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.animator.play("idle", restart=True)
            return

        if self.state == "attack":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            finished = self.animator.update(dt)
            if (
                self.animator.frame_index >= TOAD_ATTACK_ACTIVE_FRAMES[0]
                and not self._attack_sfx_played
            ):
                self._attack_sfx_played = True
                self._pending_sfx.append(("play", "enemy_sword_slash"))
            if finished:
                self.state = "idle"
                self.attack_cooldown_remaining = TOAD_ATTACK_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 85
        if (
            abs(delta_x) <= TOAD_ATTACK_RANGE
            and vertical_overlap
            and self.attack_cooldown_remaining <= 0.0
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "attack"
            self._attack_sfx_played = False
            self.animator.play("attack", restart=True)
        else:
            if abs(delta_x) <= TOAD_DETECTION_RANGE and vertical_overlap:
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = self.facing * TOAD_CHASE_SPEED * self.speed_multiplier
            else:
                if self.rect.left <= self.patrol_left:
                    self.facing = 1
                elif self.rect.right >= self.patrol_right:
                    self.facing = -1
                self.velocity.x = self.facing * TOAD_PATROL_SPEED * self.speed_multiplier
            self.state = "walk"
            self.animator.play("walk")

        self._move_physics(collision_rects, one_way_rects, dt)
        self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if (
            not self.active
            or self.state != "attack"
            or self.animator.frame_index not in TOAD_ATTACK_ACTIVE_FRAMES
        ):
            return None
        width, height = TOAD_ATTACK_HITBOX_SIZE
        top = self.rect.centery - height // 2
        left = self.rect.right - 8 if self.facing > 0 else self.rect.left - width + 8
        return pygame.Rect(left, top, width, height)


class Slime(Enemy):
    """Hopping enemy whose descending body and landing are its attack."""

    mob_key = "slime"
    _animation_cache: dict[str, dict[str, list[pygame.Surface]]] = {}

    SPECS = {
        "idle": EnemyAnimationSpec(7.0),
        "jump_start": EnemyAnimationSpec(14.0, loop=False),
        "jump_up": EnemyAnimationSpec(1.0),
        "jump_transition": EnemyAnimationSpec(14.0, loop=False),
        "jump_down": EnemyAnimationSpec(1.0),
        "jump_land": EnemyAnimationSpec(14.0, loop=False),
        "hurt": EnemyAnimationSpec(18.0, loop=False),
        "death": EnemyAnimationSpec(16.0, loop=False),
    }

    def __init__(
        self,
        spawn: tuple[int, int],
        patrol_bounds: tuple[int, int],
        color: str,
    ) -> None:
        if color not in {"Blue", "Red", "Green"}:
            raise ValueError("Slimes must be Blue, Red, or Green")
        if color not in Slime._animation_cache:
            root = Path("animations/enemy/Slime")
            frame_size = (96, 32)
            Slime._animation_cache[color] = {
                "idle": _sheet_frames(
                    root / "Idle" / f"Sprite Sheet - {color} Idle.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "jump_start": _sheet_frames(
                    root / "Jump" / f"Sprite Sheet - {color} Jump Start-up.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "jump_up": _sheet_frames(
                    root / "Jump" / f"Sprite Sheet - {color} Jump Up.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "jump_transition": _sheet_frames(
                    root / "Jump" / f"Sprite Sheet - {color} Jump to Fall.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "jump_down": _sheet_frames(
                    root / "Jump" / f"Sprite Sheet - {color} Jump Down.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "jump_land": _sheet_frames(
                    root / "Jump" / f"Sprite Sheet - {color} Jump Land.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "hurt": _sheet_frames(
                    root / "Hurt" / f"Sprite Sheet - {color} Hurt - No Flash.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
                "death": _sheet_frames(
                    root / "Death" / f"Sprite Sheet - {color} Death - No Flash.png",
                    frame_size,
                    SLIME_SPRITE_SIZE,
                ),
            }
        animations = Slime._animation_cache[color]
        slime_damage = SLIME_RED_DAMAGE if color == "Red" else SLIME_DAMAGE
        super().__init__(
            spawn,
            patrol_bounds,
            size=(SLIME_WIDTH, SLIME_HEIGHT),
            sprite_ground_sink=SLIME_SPRITE_GROUND_SINK,
            max_health=SLIME_MAX_HEALTH,
            damage=slime_damage,
            animator=EnemyAnimator(animations, self.SPECS, "idle"),
        )
        self.color = color
        self.is_slick = color == "Green"
        self.patrol_jump_speed = (
            SLIME_GREEN_PATROL_JUMP_SPEED if self.is_slick else SLIME_PATROL_JUMP_SPEED
        )
        self.chase_jump_speed = (
            SLIME_GREEN_CHASE_JUMP_SPEED if self.is_slick else SLIME_CHASE_JUMP_SPEED
        )
        self.jump_cooldown_duration = (
            SLIME_GREEN_JUMP_COOLDOWN if self.is_slick else SLIME_JUMP_COOLDOWN
        )
        self.jump_cooldown_remaining = 0.35
        self.pending_jump_speed = self.patrol_jump_speed

    def _reset_behavior(self) -> None:
        self.jump_cooldown_remaining = 0.35
        self.pending_jump_speed = self.patrol_jump_speed

    def on_hit_player(self, player: Any) -> None:
        if self.color == "Blue":
            player.apply_slow(SLIME_BLUE_SLOW_DURATION, SLIME_BLUE_SLOW_MULTIPLIER)

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if not self.active:
            self._update_dead(collision_rects, one_way_rects, dt)
            return

        self.jump_cooldown_remaining = max(0.0, self.jump_cooldown_remaining - dt)
        if self.state == "hurt":
            hurt_decay = SLIME_GREEN_SLICK_DECAY if self.is_slick else 6.0
            self.velocity.x *= max(0.0, 1.0 - hurt_decay * dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle" if self.grounded else "jump_down"
                self.animator.play(self.state, restart=True)
            return

        if self.state == "jump_start":
            if self.is_slick:
                self.velocity.x *= max(0.0, 1.0 - SLIME_GREEN_SLICK_DECAY * dt)
            else:
                self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.velocity.x = (
                    self.facing * self.pending_jump_speed * self.speed_multiplier
                )
                self.velocity.y = -SLIME_JUMP_SPEED
                self.grounded = False
                self.state = "jump_up"
                self.animator.play("jump_up", restart=True)
            return

        if self.state in {"jump_up", "jump_transition", "jump_down"}:
            if self.state == "jump_up" and self.velocity.y >= -80:
                self.state = "jump_transition"
                self.animator.play("jump_transition", restart=True)
            elif self.state == "jump_transition" and self.velocity.y > 100:
                self.state = "jump_down"
                self.animator.play("jump_down", restart=True)
            landed = self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.update(dt)
            if landed:
                if not self.is_slick:
                    self.velocity.x = 0.0
                self.state = "jump_land"
                self.animator.play("jump_land", restart=True)
            return

        if self.state == "jump_land":
            if self.is_slick:
                self.velocity.x *= max(0.0, 1.0 - SLIME_GREEN_SLICK_DECAY * dt)
            else:
                self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.jump_cooldown_remaining = self.jump_cooldown_duration
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        if self.jump_cooldown_remaining <= 0.0:
            if abs(delta_x) <= SLIME_DETECTION_RANGE:
                self.facing = 1 if delta_x >= 0 else -1
                self.pending_jump_speed = self.chase_jump_speed
            else:
                if self.rect.left <= self.patrol_left:
                    self.facing = 1
                elif self.rect.right >= self.patrol_right:
                    self.facing = -1
                self.pending_jump_speed = self.patrol_jump_speed
            self.state = "jump_start"
            self.animator.play("jump_start", restart=True)
        else:
            self.state = "idle"
            if self.is_slick:
                self.velocity.x *= max(0.0, 1.0 - SLIME_GREEN_SLICK_DECAY * dt)
            else:
                self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.play("idle")
            self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if not self.active:
            return None
        if self.state == "jump_down" and self.velocity.y > 100:
            return self.rect.inflate(8, 6)
        if self.state == "jump_land" and self.animator.frame_index <= 1:
            return self.rect.inflate(14, 8)
        return None


def create_level_one_enemies() -> list[Enemy]:
    """Create lively pairs while keeping patrol pockets on solid ground."""
    # Imported here to keep the shared enemy base free of circular imports.
    from new_enemies import Crow

    return [
        Slime((560, GROUND_Y - SLIME_HEIGHT), (300, 780), "Blue"),
        Toad((1040, GROUND_Y - TOAD_HEIGHT), (840, 1370)),
        Slime((2020, GROUND_Y - SLIME_HEIGHT), (1700, 2240), "Blue"),
        Toad((2580, GROUND_Y - TOAD_HEIGHT), (2320, 2770)),
        Toad((3520, GROUND_Y - TOAD_HEIGHT), (3160, 3700)),
        Slime((3970, GROUND_Y - SLIME_HEIGHT), (3770, 4140), "Red"),
        Slime((4760, GROUND_Y - SLIME_HEIGHT), (4450, 4950), "Red"),
        Toad((5250, GROUND_Y - TOAD_HEIGHT), (5050, 5450)),
        Slime((6200, GROUND_Y - SLIME_HEIGHT), (5850, 6350), "Blue"),
        Toad((6750, GROUND_Y - TOAD_HEIGHT), (6450, 6920)),
        Slime((7440, GROUND_Y - SLIME_HEIGHT), (7300, 7650), "Blue"),
        Toad((7880, GROUND_Y - TOAD_HEIGHT), (7720, 8050)),
        Slime((8170, GROUND_Y - SLIME_HEIGHT), (8110, 8330), "Red"),
        Slime((8820, GROUND_Y - SLIME_HEIGHT), (8680, 8980), "Red"),
        Toad((9080, GROUND_Y - TOAD_HEIGHT), (9020, 9180)),
        Crow((1540, 330), (1250, 2060)),
        Crow((4380, 300), (4100, 5100)),
        Crow((7180, 320), (6750, 7700)),
    ]

