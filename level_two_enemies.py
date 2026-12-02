"""Level 2 enemy animations and behavior."""

from pathlib import Path
import math
import random

import pygame

from enemy import Enemy, EnemyAnimationSpec, EnemyAnimator
from settings import (
    BEAST_CHARGE_COOLDOWN,
    BEAST_CHARGE_DURATION,
    BEAST_CHARGE_SPEED,
    BEAST_DAMAGE,
    BEAST_DETECTION_RANGE,
    BEAST_HEIGHT,
    BEAST_MAX_HEALTH,
    BEAST_SPRITE_SIZE,
    BEAST_WIDTH,
    CULTIST_ATTACK_COOLDOWN,
    CULTIST_ATTACK_RANGE,
    CULTIST_DAMAGE,
    CULTIST_HEIGHT,
    CULTIST_MAX_HEALTH,
    CULTIST_PROJECTILE_SPEED,
    CULTIST_REVEAL_DURATION,
    CULTIST_REVEAL_RANGE,
    CULTIST_SPRITE_SIZE,
    CULTIST_WIDTH,
    ENEMY_KNOCKBACK_SPEED,
    ENEMY_RESPAWN_DELAY,
    FLAME_CHASE_SPEED,
    FLAME_DAMAGE,
    FLAME_DASH_COOLDOWN,
    FLAME_DASH_DURATION,
    FLAME_DASH_SPEED,
    FLAME_DETECTION_RANGE,
    FLAME_HEIGHT,
    FLAME_MAX_HEALTH,
    FLAME_SPRITE_SIZE,
    FLAME_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    ZOMBIE_ATTACK_COOLDOWN,
    ZOMBIE_ATTACK_RANGE,
    ZOMBIE_CHASE_SPEED,
    ZOMBIE_DAMAGE,
    ZOMBIE_DETECTION_RANGE,
    ZOMBIE_HEIGHT,
    ZOMBIE_MAX_HEALTH,
    ZOMBIE_PATROL_SPEED,
    ZOMBIE_SPRITE_SIZE,
    ZOMBIE_WIDTH,
)


def _grid_row(
    path: Path,
    frame_size: tuple[int, int],
    row: int,
    columns: range,
    target_size: tuple[int, int],
) -> list[pygame.Surface]:
    sheet = pygame.image.load(path).convert_alpha()
    frame_width, frame_height = frame_size
    frames = []
    for column in columns:
        source = pygame.Rect(
            column * frame_width,
            row * frame_height,
            frame_width,
            frame_height,
        )
        frames.append(
            pygame.transform.scale(sheet.subsurface(source).copy(), target_size)
        )
    return frames


def _directional_sheet(
    path: Path, target_size: tuple[int, int]
) -> dict[str, list[pygame.Surface]]:
    """Load four animation frames for each viewing direction."""
    sheet = pygame.image.load(path).convert_alpha()
    directions = {"front": 0, "back": 1, "left": 2, "right": 3}
    return {
        name: [
            pygame.transform.scale(
                sheet.subsurface(pygame.Rect(column * 16, row * 16, 16, 16)).copy(),
                target_size,
            )
            for row in range(4)
        ]
        for name, column in directions.items()
    }


class Zombie(Enemy):
    """Ground melee enemy using only sheet rows 1, 2, 3, and 6."""

    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(7.0),
        "walk": EnemyAnimationSpec(9.0),
        "attack": EnemyAnimationSpec(12.0, loop=False),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(8.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Zombie._animation_cache is None:
            path = Path("animations/enemy/Zombie/Zombie.png")
            Zombie._animation_cache = {
                "idle": _grid_row(path, (32, 32), 0, range(8), ZOMBIE_SPRITE_SIZE),
                "attack": _grid_row(path, (32, 32), 1, range(7), ZOMBIE_SPRITE_SIZE),
                "walk": _grid_row(path, (32, 32), 2, range(8), ZOMBIE_SPRITE_SIZE),
                "hurt": _grid_row(path, (32, 32), 5, range(2, 4), ZOMBIE_SPRITE_SIZE),
                "death": _grid_row(path, (32, 32), 5, range(3, 8), ZOMBIE_SPRITE_SIZE),
            }
        super().__init__(
            spawn,
            patrol_bounds,
            size=(ZOMBIE_WIDTH, ZOMBIE_HEIGHT),
            sprite_ground_sink=0,
            max_health=ZOMBIE_MAX_HEALTH,
            damage=ZOMBIE_DAMAGE,
            animator=EnemyAnimator(Zombie._animation_cache, self.SPECS, "idle"),
        )
        self.attack_cooldown_remaining = 0.0

    def _reset_behavior(self) -> None:
        self.attack_cooldown_remaining = 0.0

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
            if self.animator.update(dt):
                self.state = "idle"
                self.attack_cooldown_remaining = ZOMBIE_ATTACK_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 90
        if (
            abs(delta_x) <= ZOMBIE_ATTACK_RANGE
            and vertical_overlap
            and self.attack_cooldown_remaining <= 0.0
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "attack"
            self.animator.play("attack", restart=True)
        else:
            if abs(delta_x) <= ZOMBIE_DETECTION_RANGE and vertical_overlap:
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = self.facing * ZOMBIE_CHASE_SPEED
            else:
                if self.rect.left <= self.patrol_left:
                    self.facing = 1
                elif self.rect.right >= self.patrol_right:
                    self.facing = -1
                self.velocity.x = self.facing * ZOMBIE_PATROL_SPEED
            self.state = "walk"
            self.animator.play("walk")

        self._move_physics(collision_rects, one_way_rects, dt)
        self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if (
            not self.active
            or self.state != "attack"
            or self.animator.frame_index not in (2, 3, 4)
        ):
            return None
        width, height = 66, 48
        left = self.rect.right - 8 if self.facing > 0 else self.rect.left - width + 8
        return pygame.Rect(left, self.rect.centery - height // 2, width, height)


class CultistProjectile:
    def __init__(self, origin: pygame.Vector2, target: pygame.Vector2) -> None:
        direction = target - origin
        if direction.length_squared() == 0:
            direction.x = 1
        direction = direction.normalize()
        self.position = origin.copy()
        self.velocity = direction * CULTIST_PROJECTILE_SPEED
        self.rect = pygame.Rect(0, 0, 22, 16)
        self.rect.center = (round(origin.x), round(origin.y))
        self.elapsed = 0.0
        self.alive = True

    def update(self, collision_rects: list[pygame.Rect], dt: float) -> None:
        self.elapsed += dt
        self.position += self.velocity * dt
        self.rect.center = (round(self.position.x), round(self.position.y))
        if self.elapsed >= 3.0 or any(
            self.rect.colliderect(obstacle) for obstacle in collision_rects
        ):
            self.alive = False

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        center = (self.rect.centerx - camera_x, self.rect.centery - camera_y)
        glow = pygame.Surface((52, 52), pygame.SRCALPHA)
        pygame.draw.circle(glow, (232, 38, 48, 38), (26, 26), 24)
        pygame.draw.circle(glow, (246, 72, 53, 90), (26, 26), 15)
        surface.blit(glow, glow.get_rect(center=center))
        pygame.draw.circle(surface, (255, 176, 85), center, 7)
        pygame.draw.circle(surface, (255, 235, 178), center, 3)


class Cultist(Enemy):
    """Dormant ranged enemy that reveals itself and casts fireballs."""

    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(6.0),
        "side": EnemyAnimationSpec(6.0),
        "cast": EnemyAnimationSpec(8.0, loop=False),
        "hurt": EnemyAnimationSpec(10.0, loop=False),
        "death": EnemyAnimationSpec(7.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Cultist._animation_cache is None:
            path = Path("animations/enemy/Cultist/cultist.png")
            Cultist._animation_cache = {
                "idle": _grid_row(path, (64, 64), 0, range(4), CULTIST_SPRITE_SIZE),
                "side": _grid_row(path, (64, 64), 1, range(4), CULTIST_SPRITE_SIZE),
                "cast": _grid_row(path, (64, 64), 2, range(4), CULTIST_SPRITE_SIZE),
                "hurt": _grid_row(path, (64, 64), 3, range(4), CULTIST_SPRITE_SIZE),
                "death": _grid_row(path, (64, 64), 4, range(4), CULTIST_SPRITE_SIZE),
            }
        super().__init__(
            spawn,
            patrol_bounds,
            size=(CULTIST_WIDTH, CULTIST_HEIGHT),
            sprite_ground_sink=0,
            max_health=CULTIST_MAX_HEALTH,
            damage=CULTIST_DAMAGE,
            animator=EnemyAnimator(Cultist._animation_cache, self.SPECS, "idle"),
        )
        self.revealed = False
        self.visible = False
        self.reveal_elapsed = 0.0
        self.attack_cooldown_remaining = 0.0
        self.projectile: CultistProjectile | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        self.revealed = False
        self.visible = False
        self.reveal_elapsed = 0.0
        self.attack_cooldown_remaining = 0.0
        self.projectile = None
        self.projectile_fired = False

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.revealed:
            return False
        return super().take_damage(amount, attack_id, strike_direction)

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if self.projectile is not None:
            self.projectile.update(collision_rects, dt)
            if not self.projectile.alive:
                self.projectile = None

        if not self.active:
            self._update_dead(collision_rects, one_way_rects, dt)
            return

        delta = pygame.Vector2(
            player_rect.centerx - self.rect.centerx,
            player_rect.centery - self.rect.centery,
        )
        if not self.revealed:
            self._move_physics(collision_rects, one_way_rects, dt)
            if abs(delta.x) <= CULTIST_REVEAL_RANGE and abs(delta.y) < 260:
                self.revealed = True
                self.visible = True
                self.state = "reveal"
                self.reveal_elapsed = 0.0
                self.animator.play("idle", restart=True)
            return

        if self.state == "reveal":
            self.reveal_elapsed += dt
            self.animator.update(dt)
            if self.reveal_elapsed >= CULTIST_REVEAL_DURATION:
                self.state = "idle"
                self.attack_cooldown_remaining = 0.65
            return

        self.attack_cooldown_remaining = max(
            0.0, self.attack_cooldown_remaining - dt
        )
        self.facing = 1 if delta.x >= 0 else -1

        if self.state == "hurt":
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.animator.play("side", restart=True)
            return
        if self.state == "cast":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.frame_index >= 2 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 26,
                    self.rect.centery - 16,
                )
                self.projectile = CultistProjectile(
                    origin, pygame.Vector2(player_rect.center)
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.attack_cooldown_remaining = CULTIST_ATTACK_COOLDOWN
                self.animator.play("side", restart=True)
            return

        if (
            abs(delta.x) <= CULTIST_ATTACK_RANGE
            and self.attack_cooldown_remaining <= 0.0
            and self.projectile is None
        ):
            self.state = "cast"
            self.projectile_fired = False
            self.animator.play("cast", restart=True)
        else:
            self.state = "idle"
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.play("side")
            self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        return self.projectile.rect if self.projectile is not None else None

    def consume_active_attack(self) -> None:
        if self.projectile is not None:
            self.projectile.alive = False
            self.projectile = None

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        if self.visible:
            image = self.animator.frame(self.facing)
            if self.state == "reveal":
                progress = min(1.0, self.reveal_elapsed / CULTIST_REVEAL_DURATION)
                image = image.copy()
                image.set_alpha(round(255 * progress))
            image_rect = image.get_rect(
                centerx=self.rect.centerx - camera_x,
                bottom=self.rect.bottom - camera_y + self.sprite_ground_sink,
            )
            surface.blit(image, image_rect)
        if self.projectile is not None:
            self.projectile.draw(surface, camera_x, camera_y)


class DirectionalEnemy(Enemy):
    """Base for four-direction idle sheets with procedural combat reactions."""

    ORIENTATIONS = ("left", "front", "right", "back")

    def __init__(self, *args, seed: int, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.orientation = "left"
        self.look_elapsed = 0.0
        self.look_duration = 1.1
        self.hurt_remaining = 0.0
        self.death_elapsed = 0.0
        self.rng = random.Random(seed)

    def _choose_idle_orientation(self) -> None:
        choices = [name for name in self.ORIENTATIONS if name != self.orientation]
        self.orientation = self.rng.choice(choices)
        self.animator.play(self.orientation, restart=True)
        self.look_elapsed = 0.0
        self.look_duration = self.rng.uniform(0.85, 1.7)

    def _update_idle_look(self, dt: float) -> None:
        self.look_elapsed += dt
        if self.look_elapsed >= self.look_duration:
            self._choose_idle_orientation()
        self.animator.update(dt)

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.active or attack_id == self.last_hit_attack_id:
            return False
        self.last_hit_attack_id = attack_id
        self.health = max(0, self.health - amount)
        self.velocity.x = strike_direction * ENEMY_KNOCKBACK_SPEED
        if self.health <= 0:
            self.active = False
            self.state = "death"
            self.death_elapsed = 0.0
            self.respawn_elapsed = 0.0
        else:
            self.state = "hurt"
            self.hurt_remaining = 0.16
        return True

    def _update_procedural_death(self, dt: float) -> bool:
        if self.active:
            return False
        self.respawn_elapsed += dt
        self.death_elapsed += dt
        if self.death_elapsed >= 0.5:
            self.visible = False
        if self.respawn_elapsed >= ENEMY_RESPAWN_DELAY:
            self.reset()
            self.orientation = "left"
            self.animator.play("left", restart=True)
        return True

    def _reset_behavior(self) -> None:
        self.orientation = "left"
        self.look_elapsed = 0.0
        self.look_duration = 1.1
        self.hurt_remaining = 0.0
        self.death_elapsed = 0.0

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        if not self.visible:
            return
        image = self.animator.frame(1)
        if self.state == "hurt":
            image = image.copy()
            image.fill((95, 95, 95, 0), special_flags=pygame.BLEND_RGBA_ADD)
        elif self.state == "death":
            image = image.copy()
            image.set_alpha(round(255 * max(0.0, 1.0 - self.death_elapsed / 0.5)))
        rect = image.get_rect(
            centerx=self.rect.centerx - camera_x,
            bottom=self.rect.bottom - camera_y + self.sprite_ground_sink,
        )
        if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
            surface.blit(image, rect)


class Beast(DirectionalEnemy):
    _animation_cache: dict[str, list[pygame.Surface]] | None = None

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Beast._animation_cache is None:
            Beast._animation_cache = _directional_sheet(
                Path("animations/enemy/Beast/Beast.png"), BEAST_SPRITE_SIZE
            )
        specs = {name: EnemyAnimationSpec(6.0) for name in self.ORIENTATIONS}
        animations = dict(Beast._animation_cache)
        animations["idle"] = animations["left"]
        specs["idle"] = EnemyAnimationSpec(6.0)
        super().__init__(
            spawn,
            patrol_bounds,
            size=(BEAST_WIDTH, BEAST_HEIGHT),
            sprite_ground_sink=0,
            max_health=BEAST_MAX_HEALTH,
            damage=BEAST_DAMAGE,
            animator=EnemyAnimator(animations, specs, "left"),
            seed=spawn[0] * 31,
        )
        self.charge_cooldown = 0.0
        self.charge_remaining = 0.0
        self.warning_remaining = 0.0

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.charge_cooldown = 0.0
        self.charge_remaining = 0.0
        self.warning_remaining = 0.0

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if self._update_procedural_death(dt):
            return
        if self.state == "hurt":
            self.hurt_remaining -= dt
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.hurt_remaining <= 0.0:
                self.state = "idle"
            return

        self.charge_cooldown = max(0.0, self.charge_cooldown - dt)
        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 100
        if self.state == "warning":
            self.warning_remaining -= dt
            self.velocity.x = 0.0
            self.orientation = "right" if delta_x >= 0 else "left"
            self.animator.play(self.orientation)
            self.animator.update(dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.warning_remaining <= 0.0:
                self.state = "charge"
                self.charge_remaining = BEAST_CHARGE_DURATION
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = self.facing * BEAST_CHARGE_SPEED
            return
        if self.state == "charge":
            self.charge_remaining -= dt
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.update(dt)
            if self.charge_remaining <= 0.0 or self.velocity.x == 0.0:
                self.state = "idle"
                self.charge_cooldown = BEAST_CHARGE_COOLDOWN
            return

        self.velocity.x = 0.0
        self._move_physics(collision_rects, one_way_rects, dt)
        if (
            abs(delta_x) <= BEAST_DETECTION_RANGE
            and vertical_overlap
            and self.charge_cooldown <= 0.0
        ):
            self.state = "warning"
            self.warning_remaining = 0.48
            self.orientation = "right" if delta_x >= 0 else "left"
            self.animator.play(self.orientation, restart=True)
        else:
            self.state = "idle"
            self._update_idle_look(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        return self.rect.inflate(12, 6) if self.active and self.state == "charge" else None


class Flame(DirectionalEnemy):
    _animation_cache: dict[str, list[pygame.Surface]] | None = None

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Flame._animation_cache is None:
            Flame._animation_cache = _directional_sheet(
                Path("animations/enemy/Flame/SpriteSheet.png"), FLAME_SPRITE_SIZE
            )
        specs = {name: EnemyAnimationSpec(8.0) for name in self.ORIENTATIONS}
        animations = dict(Flame._animation_cache)
        animations["idle"] = animations["left"]
        specs["idle"] = EnemyAnimationSpec(8.0)
        super().__init__(
            spawn,
            patrol_bounds,
            size=(FLAME_WIDTH, FLAME_HEIGHT),
            sprite_ground_sink=0,
            max_health=FLAME_MAX_HEALTH,
            damage=FLAME_DAMAGE,
            animator=EnemyAnimator(animations, specs, "front"),
            seed=spawn[0] * 47,
        )
        self.home = pygame.Vector2(spawn)
        self.dash_cooldown = 0.8
        self.dash_remaining = 0.0
        self.warning_remaining = 0.0
        self.elapsed = 0.0

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.home = self.spawn.copy()
        self.dash_cooldown = 0.8
        self.dash_remaining = 0.0
        self.warning_remaining = 0.0
        self.elapsed = 0.0

    def _move_floating(
        self, collision_rects: list[pygame.Rect], dt: float
    ) -> None:
        old_position = self.position.copy()
        self.position += self.velocity * dt
        self.rect.topleft = (round(self.position.x), round(self.position.y))
        if any(self.rect.colliderect(obstacle) for obstacle in collision_rects):
            self.position = old_position
            self.rect.topleft = (round(self.position.x), round(self.position.y))
            self.velocity.update(0.0, 0.0)
        self.position.x = max(
            self.patrol_left, min(self.position.x, self.patrol_right - self.rect.width)
        )
        self.position.y = max(180.0, min(self.position.y, SCREEN_HEIGHT - 150.0))
        self.rect.topleft = (round(self.position.x), round(self.position.y))

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if self._update_procedural_death(dt):
            return
        self.elapsed += dt
        if self.state == "hurt":
            self.hurt_remaining -= dt
            self.velocity *= max(0.0, 1.0 - 8.0 * dt)
            self._move_floating(collision_rects, dt)
            if self.hurt_remaining <= 0.0:
                self.state = "idle"
            return

        delta = pygame.Vector2(
            player_rect.centerx - self.rect.centerx,
            player_rect.centery - self.rect.centery,
        )
        self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        if self.state == "warning":
            self.warning_remaining -= dt
            self.velocity.update(0.0, 0.0)
            self.orientation = "right" if delta.x >= 0 else "left"
            self.animator.play(self.orientation)
            self.animator.update(dt)
            if self.warning_remaining <= 0.0:
                self.state = "dash"
                self.dash_remaining = FLAME_DASH_DURATION
                direction = delta.normalize() if delta.length_squared() else pygame.Vector2(1, 0)
                self.velocity = direction * FLAME_DASH_SPEED
            return
        if self.state == "dash":
            self.dash_remaining -= dt
            self._move_floating(collision_rects, dt)
            self.animator.update(dt)
            if self.dash_remaining <= 0.0 or self.velocity.length_squared() == 0:
                self.state = "idle"
                self.dash_cooldown = FLAME_DASH_COOLDOWN
            return

        if delta.length() <= FLAME_DETECTION_RANGE:
            self.orientation = "right" if delta.x >= 0 else "left"
            self.animator.play(self.orientation)
            if delta.length_squared():
                self.velocity = delta.normalize() * FLAME_CHASE_SPEED
            self._move_floating(collision_rects, dt)
            self.animator.update(dt)
            if self.dash_cooldown <= 0.0 and delta.length() < 300:
                self.state = "warning"
                self.warning_remaining = 0.38
        else:
            target_y = self.home.y + math.sin(self.elapsed * 1.8) * 18
            self.velocity.x = (self.home.x - self.position.x) * 0.8
            self.velocity.y = (target_y - self.position.y) * 0.8
            self._move_floating(collision_rects, dt)
            self.state = "idle"
            self._update_idle_look(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        return self.rect.inflate(10, 10) if self.active and self.state == "dash" else None


def create_level_two_enemies() -> list[Enemy]:
    """Populate the crypt with distinct melee, ambush, sentinel, and flying threats."""
    enemies: list[Enemy] = [
        Zombie((520, 670 - ZOMBIE_HEIGHT), (260, 690)),
        Beast((930, 670 - BEAST_HEIGHT), (820, 1070)),
        Flame((1480, 390), (1320, 2030)),
        Cultist((1990, 670 - CULTIST_HEIGHT), (1870, 2130)),
        Zombie((2520, 620 - ZOMBIE_HEIGHT), (2400, 3020)),
        Beast((2890, 620 - BEAST_HEIGHT), (2460, 3070)),
        Flame((3770, 360), (3400, 4250)),
        Cultist((4270, 670 - CULTIST_HEIGHT), (4050, 4350)),
        Zombie((5600, 670 - ZOMBIE_HEIGHT), (5480, 6250)),
        Flame((6040, 380), (5500, 6360)),
        Cultist((7250, 620 - CULTIST_HEIGHT), (7000, 7440)),
        Beast((8210, 670 - BEAST_HEIGHT), (7840, 8500)),
        Zombie((8990, 670 - ZOMBIE_HEIGHT), (8850, 9300)),
    ]
    return enemies
