"""Level 4 enemies: v1.2 Goblin, v1.3 Flying Eye/Mushroom/Skeleton, and full enemy roster."""

from pathlib import Path
import math

import pygame

from enemy import Enemy, EnemyAnimationSpec, EnemyAnimator, Slime, Toad
from level_three_enemies import (
    Goblin,
    LevelThreeFlyingEye,
    LevelThreeMushroom,
    _load_fantasy_base_animations,
)
from level_two_enemies import Cultist, Zombie, _grid_row
from new_enemies import Crow, Dragon, FireSkull, HellBeast
from settings import (
    CULTIST_HEIGHT,
    FLYING_EYE_DAMAGE,
    FLYING_EYE_PROJECTILE_DAMAGE,
    FLYING_EYE_PROJECTILE_SPEED,
    FLYING_EYE_RANGED_COOLDOWN,
    FLYING_EYE_RANGED_RANGE,
    FLYING_EYE_SPRITE_SIZE,
    GOBLIN_DAMAGE,
    GOBLIN_HEIGHT,
    GOBLIN_MAX_HEALTH,
    GOBLIN_SPECIAL_COOLDOWN,
    GOBLIN_SPECIAL_DAMAGE,
    GOBLIN_SPRITE_SIZE,
    GOBLIN_WIDTH,
    LEVEL_FOUR_RESPAWN_DELAY,
    MUSHROOM_DAMAGE,
    MUSHROOM_HEIGHT,
    MUSHROOM_MELEE_RANGE,
    MUSHROOM_PROJECTILE_DAMAGE,
    MUSHROOM_PROJECTILE_SPEED,
    MUSHROOM_RANGED_COOLDOWN,
    MUSHROOM_RANGED_RANGE,
    MUSHROOM_SPRITE_SIZE,
    SKELETON_ATTACK_COOLDOWN,
    SKELETON_ATTACK_RANGE,
    SKELETON_CHASE_SPEED,
    SKELETON_DAMAGE,
    SKELETON_DETECTION_RANGE,
    SKELETON_HEIGHT,
    SKELETON_MAX_HEALTH,
    SKELETON_PATROL_SPEED,
    SKELETON_PROJECTILE_DAMAGE,
    SKELETON_PROJECTILE_SPEED,
    SKELETON_RANGED_COOLDOWN,
    SKELETON_RANGED_RANGE,
    SKELETON_SHIELD_COOLDOWN,
    SKELETON_SHIELD_DURATION,
    SKELETON_SPRITE_SIZE,
    SKELETON_WIDTH,
    SLIME_HEIGHT,
    TOAD_HEIGHT,
    ZOMBIE_HEIGHT,
)


class AnimatedEnemyProjectile:
    """Reusable sprite-animated enemy projectile with flight loop and burst frames."""

    _frame_cache: dict[
        tuple[str, tuple[int, int], tuple[int, int]], list[pygame.Surface]
    ] = {}

    def __init__(
        self,
        sprite_path: Path,
        frame_size: tuple[int, int],
        target_size: tuple[int, int],
        *,
        loop_count: int,
        origin: pygame.Vector2,
        target: pygame.Vector2,
        speed: float,
        damage: int,
        hitbox_size: tuple[int, int],
        gravity: float = 0.0,
        velocity_override: pygame.Vector2 | None = None,
    ) -> None:
        key = (sprite_path.as_posix(), frame_size, target_size)
        if key not in AnimatedEnemyProjectile._frame_cache:
            sheet = pygame.image.load(sprite_path).convert_alpha()
            fw, fh = frame_size
            count = sheet.get_width() // fw
            AnimatedEnemyProjectile._frame_cache[key] = [
                pygame.transform.scale(
                    sheet.subsurface(pygame.Rect(i * fw, 0, fw, fh)).copy(),
                    target_size,
                )
                for i in range(count)
            ]
        self.frames = AnimatedEnemyProjectile._frame_cache[key]
        self.loop_count = max(1, min(loop_count, len(self.frames) - 1))

        if velocity_override is not None:
            self.velocity = velocity_override.copy()
        else:
            direction = target - origin
            if direction.length_squared() == 0:
                direction.x = 1
            direction = direction.normalize()
            self.velocity = direction * speed
        self.position = origin.copy()
        self.gravity = gravity
        self.damage = damage
        self.rect = pygame.Rect(0, 0, *hitbox_size)
        self.rect.center = (round(origin.x), round(origin.y))
        self.elapsed = 0.0
        self.frame_position = 0.0
        self.bursting = False
        self.alive = True

    def trigger_burst(self) -> None:
        if not self.bursting:
            self.bursting = True
            self.velocity.update(0.0, 0.0)
            self.frame_position = float(self.loop_count)

    @property
    def hitbox(self) -> pygame.Rect | None:
        return None if (not self.alive or self.bursting) else self.rect

    def update(self, collision_rects: list[pygame.Rect], dt: float) -> None:
        if not self.alive:
            return
        if self.bursting:
            self.frame_position += 16.0 * dt
            if self.frame_position >= len(self.frames):
                self.alive = False
            return

        self.elapsed += dt
        self.velocity.y += self.gravity * dt
        self.position += self.velocity * dt
        self.rect.center = (round(self.position.x), round(self.position.y))
        self.frame_position = (self.frame_position + 12.0 * dt) % self.loop_count
        if self.elapsed >= 3.2 or any(
            self.rect.colliderect(obstacle) for obstacle in collision_rects
        ):
            self.trigger_burst()

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        if not self.alive:
            return
        idx = min(int(self.frame_position), len(self.frames) - 1)
        image = self.frames[idx]
        if self.velocity.x < 0:
            image = pygame.transform.flip(image, True, False)
        rect = image.get_rect(
            center=(self.rect.centerx - camera_x, self.rect.centery - camera_y)
        )
        surface.blit(image, rect)


class LevelFourGoblin(Goblin):
    """Goblin v2 combining basic dagger slashes with v1.2 acrobatic Attack2 lunges."""

    _v2_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        **Goblin.SPECS,
        "special": EnemyAnimationSpec(14.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFourGoblin._v2_cache is None:
            animations = _load_fantasy_base_animations(
                "Goblin",
                "Idle",
                GOBLIN_SPRITE_SIZE,
                include_run=True,
            )
            animations["special"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.2)/Goblin/Attack2.png"),
                (150, 150),
                0,
                range(8),
                GOBLIN_SPRITE_SIZE,
            )
            LevelFourGoblin._v2_cache = animations
        Enemy.__init__(
            self,
            spawn,
            patrol_bounds,
            size=(GOBLIN_WIDTH, GOBLIN_HEIGHT),
            sprite_ground_sink=2,
            max_health=GOBLIN_MAX_HEALTH,
            damage=GOBLIN_DAMAGE,
            animator=EnemyAnimator(LevelFourGoblin._v2_cache, self.SPECS, "idle"),
        )
        self.attack_cooldown_remaining = 0.0
        self.special_cooldown = 1.0
        self._attack_hit_connected = False
        self._attack_sfx_played = False

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.special_cooldown = 1.0
        self.damage = self.scaled_damage(GOBLIN_DAMAGE)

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
        self.special_cooldown = max(0.0, self.special_cooldown - dt)

        if self.state == "special":
            frame = self.animator.frame_index
            if frame in (0, 1, 5, 6):
                self.velocity.x = self.facing * 265.0 * self.speed_multiplier
            else:
                self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            finished = self.animator.update(dt)
            if self.animator.frame_index >= 6 and not self._attack_sfx_played:
                self._attack_sfx_played = True
                self._pending_sfx.append(("play", "enemy_sword_slash"))
            if finished:
                self.state = "idle"
                self.damage = self.scaled_damage(GOBLIN_DAMAGE)
                self.special_cooldown = GOBLIN_SPECIAL_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        if self.state in ("idle", "run"):
            delta_x = player_rect.centerx - self.rect.centerx
            vertical_overlap = abs(player_rect.centery - self.rect.centery) < 90
            if (
                abs(delta_x) <= 185
                and vertical_overlap
                and self.special_cooldown <= 0.0
            ):
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = 0.0
                self.damage = self.scaled_damage(GOBLIN_SPECIAL_DAMAGE)
                self.state = "special"
                self._attack_hit_connected = False
                self._attack_sfx_played = False
                self.animator.play("special", restart=True)
                return

        super().update(player_rect, collision_rects, one_way_rects, dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if not self.active or self._attack_hit_connected:
            return None
        if self.state == "special" and self.animator.frame_index in (6, 7):
            width, height = 86, 44
            left = self.rect.right - 10 if self.facing > 0 else self.rect.left - width + 10
            return pygame.Rect(left, self.rect.bottom - height - 2, width, height)
        return super().active_attack_hitbox


class LevelFourMushroom(LevelThreeMushroom):
    """Mushroom v3 keeping melee + Attack2 slam and adding v1.3 Attack3 spore projectile."""

    _v3_cache: dict[str, list[pygame.Surface]] | None = None
    projectile_explodes_on_hit = True
    SPECS = {
        **LevelThreeMushroom.SPECS,
        "ranged": EnemyAnimationSpec(14.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFourMushroom._v3_cache is None:
            animations = _load_fantasy_base_animations(
                "Mushroom",
                "Idle",
                MUSHROOM_SPRITE_SIZE,
                include_run=True,
            )
            animations["special"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.2)/Mushroom/Attack2.png"),
                (150, 150),
                0,
                range(8),
                MUSHROOM_SPRITE_SIZE,
            )
            animations["ranged"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Mushroom/Attack3.png"),
                (150, 150),
                0,
                range(11),
                MUSHROOM_SPRITE_SIZE,
            )
            LevelFourMushroom._v3_cache = animations
        super().__init__(spawn, patrol_bounds)
        self.animator = EnemyAnimator(LevelFourMushroom._v3_cache, self.SPECS, "idle")
        self.ranged_cooldown = 1.1
        self.projectile: AnimatedEnemyProjectile | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.ranged_cooldown = 1.1
        self.projectile = None
        self.projectile_fired = False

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

        self.ranged_cooldown = max(0.0, self.ranged_cooldown - dt)
        if self.state == "ranged":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.frame_index >= 8 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 24,
                    self.rect.top + 28,
                )
                self.projectile = AnimatedEnemyProjectile(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Mushroom/Projectile_sprite.png"),
                    (50, 50),
                    (78, 78),
                    loop_count=4,
                    origin=origin,
                    target=pygame.Vector2(player_rect.center),
                    speed=MUSHROOM_PROJECTILE_SPEED * self.speed_multiplier,
                    damage=self.scaled_damage(MUSHROOM_PROJECTILE_DAMAGE),
                    hitbox_size=(22, 22),
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.damage = self.scaled_damage(MUSHROOM_DAMAGE)
                self.ranged_cooldown = MUSHROOM_RANGED_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 160
        if (
            self.state in ("idle", "run")
            and MUSHROOM_MELEE_RANGE < abs(delta_x) <= MUSHROOM_RANGED_RANGE
            and vertical_overlap
            and self.ranged_cooldown <= 0.0
            and self.projectile is None
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "ranged"
            self.projectile_fired = False
            self.animator.play("ranged", restart=True)
            return

        super().update(player_rect, collision_rects, one_way_rects, dt)

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        hits = super().active_attack_hitboxes
        if self.projectile is not None and self.projectile.hitbox is not None:
            hits.append((self.projectile.hitbox, self.projectile.damage, "projectile"))
        return hits

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        body = super().active_attack_hitbox
        if body is not None:
            return body
        return self.projectile.hitbox if self.projectile is not None else None

    def consume_active_attack_kind(self, kind: str) -> None:
        if kind == "projectile":
            if self.projectile is not None and not self.projectile.bursting:
                self.projectile.trigger_burst()
                self._pending_sfx.append(("play", "bomb_explode"))
        else:
            super().consume_active_attack()

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        super().draw(surface, camera_x, camera_y)
        if self.projectile is not None:
            self.projectile.draw(surface, camera_x, camera_y)


class LevelFourFlyingEye(LevelThreeFlyingEye):
    """Flying Eye v3 keeping bite + Attack2 dive and adding v1.3 Attack3 orb shot."""

    _v3_cache: dict[str, list[pygame.Surface]] | None = None
    projectile_explodes_on_hit = True
    SPECS = {
        **LevelThreeFlyingEye.SPECS,
        "ranged": EnemyAnimationSpec(12.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFourFlyingEye._v3_cache is None:
            animations = _load_fantasy_base_animations(
                "Flying eye",
                "Flight",
                FLYING_EYE_SPRITE_SIZE,
            )
            animations["special"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.2)/Flying eye/Attack2.png"),
                (150, 150),
                0,
                range(8),
                FLYING_EYE_SPRITE_SIZE,
            )
            animations["ranged"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Flying eye/Attack3.png"),
                (150, 150),
                0,
                range(6),
                FLYING_EYE_SPRITE_SIZE,
            )
            LevelFourFlyingEye._v3_cache = animations
        super().__init__(spawn, patrol_bounds)
        self.animator = EnemyAnimator(LevelFourFlyingEye._v3_cache, self.SPECS, "idle")
        self.ranged_cooldown = 1.3
        self.projectile: AnimatedEnemyProjectile | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.ranged_cooldown = 1.3
        self.projectile = None
        self.projectile_fired = False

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

        self.ranged_cooldown = max(0.0, self.ranged_cooldown - dt)
        delta = pygame.Vector2(
            player_rect.centerx - self.rect.centerx,
            player_rect.centery - self.rect.centery,
        )
        if self.state == "ranged":
            self.facing = 1 if delta.x >= 0 else -1
            self.velocity.update(0.0, 0.0)
            self._move_floating(collision_rects, dt)
            if self.animator.frame_index >= 4 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 18,
                    self.rect.centery,
                )
                self.projectile = AnimatedEnemyProjectile(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Flying eye/projectile_sprite.png"),
                    (48, 48),
                    (74, 74),
                    loop_count=3,
                    origin=origin,
                    target=pygame.Vector2(player_rect.center),
                    speed=FLYING_EYE_PROJECTILE_SPEED * self.speed_multiplier,
                    damage=self.scaled_damage(FLYING_EYE_PROJECTILE_DAMAGE),
                    hitbox_size=(20, 20),
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.damage = self.scaled_damage(FLYING_EYE_DAMAGE)
                self.ranged_cooldown = FLYING_EYE_RANGED_COOLDOWN
                self.animator.play("flight", restart=True)
            return

        if (
            self.state in ("idle", "flight")
            and 140 <= delta.length() <= FLYING_EYE_RANGED_RANGE
            and self.ranged_cooldown <= 0.0
            and self.projectile is None
        ):
            self.facing = 1 if delta.x >= 0 else -1
            self.velocity.update(0.0, 0.0)
            self.state = "ranged"
            self.projectile_fired = False
            self.animator.play("ranged", restart=True)
            return

        super().update(player_rect, collision_rects, one_way_rects, dt)

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        hits = super().active_attack_hitboxes
        if self.projectile is not None and self.projectile.hitbox is not None:
            hits.append((self.projectile.hitbox, self.projectile.damage, "projectile"))
        return hits

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        body = super().active_attack_hitbox
        if body is not None:
            return body
        return self.projectile.hitbox if self.projectile is not None else None

    def consume_active_attack_kind(self, kind: str) -> None:
        if kind == "projectile":
            if self.projectile is not None and not self.projectile.bursting:
                self.projectile.trigger_burst()
                self._pending_sfx.append(("play", "bomb_explode"))
        else:
            super().consume_active_attack()

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        super().draw(surface, camera_x, camera_y)
        if self.projectile is not None:
            self.projectile.draw(surface, camera_x, camera_y)


class LevelFourSkeleton(Enemy):
    """Skeleton warrior with melee slash, Shield guard, and v1.3 spinning Sword_sprite throw."""

    mob_key = "skeleton"
    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(6.0),
        "walk": EnemyAnimationSpec(8.0),
        "attack": EnemyAnimationSpec(14.0, loop=False),
        "shield": EnemyAnimationSpec(6.0),
        "ranged": EnemyAnimationSpec(11.0, loop=False),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(8.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFourSkeleton._animation_cache is None:
            root = Path("animations/enemy/Monsters_Creatures_Fantasy/Skeleton")
            animations = {
                "idle": _grid_row(root / "Idle.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "walk": _grid_row(root / "Walk.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "attack": _grid_row(root / "Attack.png", (150, 150), 0, range(8), SKELETON_SPRITE_SIZE),
                "shield": _grid_row(root / "Shield.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "hurt": _grid_row(root / "Take Hit.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "death": _grid_row(root / "Death.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "ranged": _grid_row(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Skeleton/Attack3.png"),
                    (150, 150),
                    0,
                    range(6),
                    SKELETON_SPRITE_SIZE,
                ),
            }
            LevelFourSkeleton._animation_cache = animations
        super().__init__(
            spawn,
            patrol_bounds,
            size=(SKELETON_WIDTH, SKELETON_HEIGHT),
            sprite_ground_sink=2,
            max_health=SKELETON_MAX_HEALTH,
            damage=SKELETON_DAMAGE,
            animator=EnemyAnimator(LevelFourSkeleton._animation_cache, self.SPECS, "idle"),
        )
        self.attack_cooldown = 0.0
        self.ranged_cooldown = 0.45
        self.shield_cooldown = 2.0
        self.shield_remaining = 0.0
        self._attack_hit_connected = False
        self._attack_sfx_played = False
        self.projectile: AnimatedEnemyProjectile | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        self.attack_cooldown = 0.0
        self.ranged_cooldown = 0.45
        self.shield_cooldown = 2.0
        self.shield_remaining = 0.0
        self.damage = self.scaled_damage(SKELETON_DAMAGE)
        self._attack_hit_connected = False
        self._attack_sfx_played = False
        self.projectile = None
        self.projectile_fired = False

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.active or attack_id == self.last_hit_attack_id:
            return False
        if self.state == "shield" and strike_direction == -self.facing:
            # Frontal hits against a raised shield deal chip damage without staggering.
            self.last_hit_attack_id = attack_id
            chip = max(1, amount // 3)
            self.health = max(0, self.health - chip)
            if self.health <= 0:
                self._die()
            return True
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

        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
        self.ranged_cooldown = max(0.0, self.ranged_cooldown - dt)
        self.shield_cooldown = max(0.0, self.shield_cooldown - dt)

        if self.state == "hurt":
            self.velocity.x *= max(0.0, 1.0 - 6.0 * dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.animator.play("idle", restart=True)
            return

        if self.state == "shield":
            self.velocity.x = 0.0
            self.shield_remaining -= dt
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.update(dt)
            if self.shield_remaining <= 0.0:
                self.state = "idle"
                self.shield_cooldown = SKELETON_SHIELD_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        if self.state == "attack":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            finished = self.animator.update(dt)
            if self.animator.frame_index >= 6 and not self._attack_sfx_played:
                self._attack_sfx_played = True
                self._pending_sfx.append(("play", "enemy_sword_slash"))
            if finished:
                self.state = "idle"
                self.attack_cooldown = SKELETON_ATTACK_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        if self.state == "ranged":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.frame_index >= 4 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 26,
                    self.rect.centery - 10,
                )
                self.projectile = AnimatedEnemyProjectile(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Skeleton/Sword_sprite.png"),
                    (92, 102),
                    (100, 112),
                    loop_count=3,
                    origin=origin,
                    target=pygame.Vector2(player_rect.center),
                    speed=SKELETON_PROJECTILE_SPEED * self.speed_multiplier,
                    damage=self.scaled_damage(SKELETON_PROJECTILE_DAMAGE),
                    hitbox_size=(28, 28),
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.ranged_cooldown = SKELETON_RANGED_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 105
        if (
            abs(delta_x) <= SKELETON_ATTACK_RANGE
            and vertical_overlap
            and self.attack_cooldown <= 0.0
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "attack"
            self._attack_hit_connected = False
            self._attack_sfx_played = False
            self.animator.play("attack", restart=True)
        elif (
            115 <= abs(delta_x) <= SKELETON_RANGED_RANGE
            and abs(player_rect.centery - self.rect.centery) < 170
            and self.ranged_cooldown <= 0.0
            and self.projectile is None
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "ranged"
            self.projectile_fired = False
            self.animator.play("ranged", restart=True)
        elif (
            abs(delta_x) <= 190
            and vertical_overlap
            and self.shield_cooldown <= 0.0
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "shield"
            self.shield_remaining = SKELETON_SHIELD_DURATION
            self.animator.play("shield", restart=True)
        else:
            if abs(delta_x) <= SKELETON_DETECTION_RANGE and vertical_overlap:
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = self.facing * SKELETON_CHASE_SPEED * self.speed_multiplier
            else:
                if self.rect.left <= self.patrol_left:
                    self.facing = 1
                elif self.rect.right >= self.patrol_right:
                    self.facing = -1
                self.velocity.x = self.facing * SKELETON_PATROL_SPEED * self.speed_multiplier
            self.state = "walk"
            self.animator.play("walk")

        self._move_physics(collision_rects, one_way_rects, dt)
        self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if self.active and self.state == "attack" and not self._attack_hit_connected:
            if self.animator.frame_index in (6, 7):
                width, height = 92, 60
                left = self.rect.right - 12 if self.facing > 0 else self.rect.left - width + 12
                return pygame.Rect(left, self.rect.bottom - height - 4, width, height)
        return self.projectile.hitbox if self.projectile is not None else None

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        hits: list[tuple[pygame.Rect, int, str]] = []
        if (
            self.active
            and self.state == "attack"
            and not self._attack_hit_connected
            and self.animator.frame_index in (6, 7)
        ):
            width, height = 92, 60
            left = self.rect.right - 12 if self.facing > 0 else self.rect.left - width + 12
            hits.append(
                (
                    pygame.Rect(left, self.rect.bottom - height - 4, width, height),
                    self.scaled_damage(SKELETON_DAMAGE),
                    "body",
                )
            )
        if self.projectile is not None and self.projectile.hitbox is not None:
            hits.append((self.projectile.hitbox, self.projectile.damage, "projectile"))
        return hits

    def consume_active_attack(self) -> None:
        self._attack_hit_connected = True

    def consume_active_attack_kind(self, kind: str) -> None:
        if kind == "projectile":
            if self.projectile is not None:
                self.projectile.trigger_burst()
        else:
            self._attack_hit_connected = True

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        super().draw(surface, camera_x, camera_y)
        if self.projectile is not None:
            self.projectile.draw(surface, camera_x, camera_y)


def create_level_four_enemies() -> list[Enemy]:
    """Populate the Heretic Cathedral with every enemy type, v1.2/v1.3 skills, and faster respawns."""
    enemies: list[Enemy] = [
        # Segment 1: (0, 670, 1100) — spawn at 120
        Slime((360, 670 - SLIME_HEIGHT), (260, 620), "Blue"),
        Toad((600, 670 - TOAD_HEIGHT), (380, 860)),
        LevelFourGoblin((840, 670 - GOBLIN_HEIGHT), (620, 1060)),
        LevelFourFlyingEye((920, 390), (480, 1140)),
        # Segment 2: (1280, 640, 870)
        Slime((1420, 640 - SLIME_HEIGHT), (1310, 1680), "Green"),
        Zombie((1640, 640 - ZOMBIE_HEIGHT), (1340, 1940)),
        LevelFourSkeleton((1880, 640 - SKELETON_HEIGHT), (1560, 2110)),
        LevelFourFlyingEye((1720, 360), (1280, 2160)),
        # Segment 3: (2330, 580, 820) — checkpoint at 2470
        Slime((2680, 580 - SLIME_HEIGHT), (2580, 2940), "Red"),
        Cultist((2860, 580 - CULTIST_HEIGHT), (2660, 3040)),
        LevelFourGoblin((2980, 580 - GOBLIN_HEIGHT), (2620, 3110)),
        LevelFourMushroom((2770, 580 - MUSHROOM_HEIGHT), (2580, 3110)),
        # Segment 4: (3330, 670, 970)
        Toad((3500, 670 - TOAD_HEIGHT), (3360, 3840)),
        LevelFourSkeleton((3760, 670 - SKELETON_HEIGHT), (3440, 4120)),
        Zombie((3960, 670 - ZOMBIE_HEIGHT), (3560, 4240)),
        Slime((4140, 670 - SLIME_HEIGHT), (3820, 4260), "Blue"),
        LevelFourFlyingEye((3840, 370), (3320, 4300)),
        # Segment 5: (4490, 560, 680)
        Slime((4620, 560 - SLIME_HEIGHT), (4520, 4920), "Green"),
        LevelFourGoblin((4820, 560 - GOBLIN_HEIGHT), (4540, 5130)),
        Cultist((5020, 560 - CULTIST_HEIGHT), (4840, 5130)),
        LevelFourFlyingEye((4840, 330), (4460, 5200)),
        # Segment 6: (5350, 670, 1010)
        LevelFourMushroom((5560, 670 - MUSHROOM_HEIGHT), (5380, 5920)),
        Zombie((5760, 670 - ZOMBIE_HEIGHT), (5420, 6160)),
        LevelFourSkeleton((6000, 670 - SKELETON_HEIGHT), (5660, 6320)),
        Slime((6180, 670 - SLIME_HEIGHT), (5860, 6320), "Red"),
        LevelFourFlyingEye((5880, 360), (5360, 6360)),
        # Segment 7: (6540, 620, 790) — checkpoint at 6680
        Toad((6880, 620 - TOAD_HEIGHT), (6780, 7220)),
        LevelFourGoblin((7040, 620 - GOBLIN_HEIGHT), (6800, 7290)),
        Cultist((7200, 620 - CULTIST_HEIGHT), (6960, 7290)),
        # Segment 8: (7510, 670, 800)
        Slime((7640, 670 - SLIME_HEIGHT), (7540, 7960), "Blue"),
        LevelFourMushroom((7860, 670 - MUSHROOM_HEIGHT), (7580, 8240)),
        LevelFourSkeleton((8080, 670 - SKELETON_HEIGHT), (7660, 8270)),
        LevelFourFlyingEye((7920, 360), (7500, 8320)),
        # Segment 9: (8490, 610, 910) — exit at 9150
        Slime((8600, 610 - SLIME_HEIGHT), (8520, 8960), "Green"),
        LevelFourGoblin((8780, 610 - GOBLIN_HEIGHT), (8540, 9080)),
        LevelFourSkeleton((8960, 610 - SKELETON_HEIGHT), (8600, 9120)),
        LevelFourFlyingEye((8860, 350), (8480, 9260)),
        FireSkull((1180, 300), (620, 1880)),
        FireSkull((4380, 290), (3720, 5050)),
        FireSkull((7420, 300), (6800, 8080)),
        Dragon((3180, 270), (2520, 4300)),
        Dragon((8080, 265), (7440, 9100)),
        HellBeast((2040, 640 - 104), (1960, 2130)),
        HellBeast((6280, 670 - 104), (6200, 6500)),
        Crow((2660, 320), (2250, 3150)),
        Crow((6900, 315), (6500, 7350)),
    ]
    for enemy in enemies:
        enemy.respawn_delay = LEVEL_FOUR_RESPAWN_DELAY
    return enemies
