"""Level 3 enemies: Goblin v1, Level 3 Flying Eye/Mushroom specials, and enemy layout."""

from pathlib import Path
import math

import pygame

from enemy import Enemy, EnemyAnimationSpec, EnemyAnimator, Slime
from level_two_enemies import Cultist, Zombie, _grid_row
from new_enemies import FireSkull
from settings import (
    CULTIST_HEIGHT,
    FLYING_EYE_CHASE_SPEED,
    FLYING_EYE_DAMAGE,
    FLYING_EYE_DETECTION_RANGE,
    FLYING_EYE_HEIGHT,
    FLYING_EYE_MAX_HEALTH,
    FLYING_EYE_MELEE_COOLDOWN,
    FLYING_EYE_MELEE_RANGE,
    FLYING_EYE_SPECIAL_COOLDOWN,
    FLYING_EYE_SPECIAL_DAMAGE,
    FLYING_EYE_SPECIAL_RANGE,
    FLYING_EYE_SPECIAL_SPEED,
    FLYING_EYE_SPRITE_SIZE,
    FLYING_EYE_WIDTH,
    GOBLIN_ATTACK_COOLDOWN,
    GOBLIN_ATTACK_RANGE,
    GOBLIN_CHASE_SPEED,
    GOBLIN_DAMAGE,
    GOBLIN_DETECTION_RANGE,
    GOBLIN_HEIGHT,
    GOBLIN_MAX_HEALTH,
    GOBLIN_PATROL_SPEED,
    GOBLIN_SPRITE_SIZE,
    GOBLIN_WIDTH,
    LEVEL_THREE_RESPAWN_DELAY,
    MUSHROOM_APPROACH_SPEED,
    MUSHROOM_DAMAGE,
    MUSHROOM_DETECTION_RANGE,
    MUSHROOM_HEIGHT,
    MUSHROOM_MAX_HEALTH,
    MUSHROOM_MELEE_COOLDOWN,
    MUSHROOM_MELEE_RANGE,
    MUSHROOM_SPECIAL_COOLDOWN,
    MUSHROOM_SPECIAL_DAMAGE,
    MUSHROOM_SPECIAL_LUNGE_SPEED,
    MUSHROOM_SPECIAL_RANGE,
    MUSHROOM_SPRITE_SIZE,
    MUSHROOM_WIDTH,
    SCREEN_HEIGHT,
    SLIME_HEIGHT,
    ZOMBIE_HEIGHT,
)


def _load_fantasy_base_animations(
    folder_name: str,
    idle_or_flight: str,
    target_size: tuple[int, int],
    *,
    include_run: bool = False,
) -> dict[str, list[pygame.Surface]]:
    root = Path("animations/enemy/Monsters_Creatures_Fantasy") / folder_name
    idle_frames = _grid_row(
        root / f"{idle_or_flight}.png",
        (150, 150),
        0,
        range(8 if idle_or_flight == "Flight" else 4),
        target_size,
    )
    animations: dict[str, list[pygame.Surface]] = {
        "idle": idle_frames,
        "attack": _grid_row(root / "Attack.png", (150, 150), 0, range(8), target_size),
        "hurt": _grid_row(root / "Take Hit.png", (150, 150), 0, range(4), target_size),
        "death": _grid_row(root / "Death.png", (150, 150), 0, range(4), target_size),
    }
    if idle_or_flight == "Flight":
        animations["flight"] = idle_frames
    if include_run:
        animations["run"] = _grid_row(
            root / "Run.png", (150, 150), 0, range(8), target_size
        )
    return animations


class Goblin(Enemy):
    """Agile ground rusher wielding a dagger (Goblin v1)."""

    mob_key = "goblin"
    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(8.0),
        "run": EnemyAnimationSpec(13.0),
        "attack": EnemyAnimationSpec(16.0, loop=False),
        "hurt": EnemyAnimationSpec(13.0, loop=False),
        "death": EnemyAnimationSpec(9.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Goblin._animation_cache is None:
            Goblin._animation_cache = _load_fantasy_base_animations(
                "Goblin",
                "Idle",
                GOBLIN_SPRITE_SIZE,
                include_run=True,
            )
        super().__init__(
            spawn,
            patrol_bounds,
            size=(GOBLIN_WIDTH, GOBLIN_HEIGHT),
            sprite_ground_sink=2,
            max_health=GOBLIN_MAX_HEALTH,
            damage=GOBLIN_DAMAGE,
            animator=EnemyAnimator(Goblin._animation_cache, self.SPECS, "idle"),
        )
        self.attack_cooldown_remaining = 0.0
        self._attack_hit_connected = False
        self._attack_sfx_played = False

    def _reset_behavior(self) -> None:
        self.attack_cooldown_remaining = 0.0
        self._attack_hit_connected = False
        self._attack_sfx_played = False

    def consume_active_attack(self) -> None:
        self._attack_hit_connected = True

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
        self.attack_cooldown_remaining = max(0.0, self.attack_cooldown_remaining - dt)

        if self.state == "hurt":
            self.velocity.x *= max(0.0, 1.0 - 7.0 * dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.animator.play("idle", restart=True)
            return

        if self.state == "attack":
            self.velocity.x = (
                self.facing * 120.0 * self.speed_multiplier
                if self.animator.frame_index in (5, 6)
                else 0.0
            )
            self._move_physics(collision_rects, one_way_rects, dt)
            finished = self.animator.update(dt)
            if self.animator.frame_index >= 6 and not self._attack_sfx_played:
                self._attack_sfx_played = True
                self._pending_sfx.append(("play", "enemy_sword_slash"))
            if finished:
                self.state = "idle"
                self.attack_cooldown_remaining = GOBLIN_ATTACK_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 90
        if (
            abs(delta_x) <= GOBLIN_ATTACK_RANGE
            and vertical_overlap
            and self.attack_cooldown_remaining <= 0.0
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.velocity.x = 0.0
            self.state = "attack"
            self._attack_hit_connected = False
            self._attack_sfx_played = False
            self.animator.play("attack", restart=True)
        else:
            if abs(delta_x) <= GOBLIN_DETECTION_RANGE and vertical_overlap:
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = self.facing * GOBLIN_CHASE_SPEED * self.speed_multiplier
            else:
                if self.rect.left <= self.patrol_left:
                    self.facing = 1
                elif self.rect.right >= self.patrol_right:
                    self.facing = -1
                self.velocity.x = self.facing * GOBLIN_PATROL_SPEED * self.speed_multiplier
            self.state = "run"
            self.animator.play("run")

        self._move_physics(collision_rects, one_way_rects, dt)
        self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if (
            not self.active
            or self.state != "attack"
            or self._attack_hit_connected
            or self.animator.frame_index not in (6, 7)
        ):
            return None
        width, height = 84, 54
        left = self.rect.right - 12 if self.facing > 0 else self.rect.left - width + 12
        return pygame.Rect(left, self.rect.centery - height // 2, width, height)


class LevelThreeMushroom(Enemy):
    """Level 3 Mushroom with close melee (Attack.png) and v1.2 heavy slam (Attack2.png)."""

    mob_key = "mushroom"
    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(6.0),
        "run": EnemyAnimationSpec(10.0),
        "attack": EnemyAnimationSpec(14.0, loop=False),
        "special": EnemyAnimationSpec(12.0, loop=False),
        "hurt": EnemyAnimationSpec(11.0, loop=False),
        "death": EnemyAnimationSpec(8.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelThreeMushroom._animation_cache is None:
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
            LevelThreeMushroom._animation_cache = animations
        super().__init__(
            spawn,
            patrol_bounds,
            size=(MUSHROOM_WIDTH, MUSHROOM_HEIGHT),
            sprite_ground_sink=2,
            max_health=MUSHROOM_MAX_HEALTH,
            damage=MUSHROOM_DAMAGE,
            animator=EnemyAnimator(LevelThreeMushroom._animation_cache, self.SPECS, "idle"),
        )
        self.melee_cooldown = 0.0
        self.special_cooldown = 0.6
        self._attack_hit_connected = False

    def _reset_behavior(self) -> None:
        self.melee_cooldown = 0.0
        self.special_cooldown = 0.6
        self.damage = self.scaled_damage(MUSHROOM_DAMAGE)
        self._attack_hit_connected = False

    def consume_active_attack(self) -> None:
        self._attack_hit_connected = True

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
        self.melee_cooldown = max(0.0, self.melee_cooldown - dt)
        self.special_cooldown = max(0.0, self.special_cooldown - dt)

        if self.state == "hurt":
            self.velocity.x *= max(0.0, 1.0 - 7.0 * dt)
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.damage = self.scaled_damage(MUSHROOM_DAMAGE)
                self.animator.play("idle", restart=True)
            return

        if self.state == "melee":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.melee_cooldown = MUSHROOM_MELEE_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        if self.state == "special":
            self.velocity.x = (
                self.facing * MUSHROOM_SPECIAL_LUNGE_SPEED * self.speed_multiplier
                if self.animator.frame_index in (6, 7)
                else 0.0
            )
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.damage = self.scaled_damage(MUSHROOM_DAMAGE)
                self.special_cooldown = MUSHROOM_SPECIAL_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 105
        if abs(delta_x) <= MUSHROOM_DETECTION_RANGE and vertical_overlap:
            self.facing = 1 if delta_x >= 0 else -1
            if abs(delta_x) <= MUSHROOM_MELEE_RANGE and self.melee_cooldown <= 0.0:
                self.velocity.x = 0.0
                self.damage = self.scaled_damage(MUSHROOM_DAMAGE)
                self.state = "melee"
                self._attack_hit_connected = False
                self.animator.play("attack", restart=True)
            elif (
                abs(delta_x) <= MUSHROOM_SPECIAL_RANGE
                and self.special_cooldown <= 0.0
            ):
                self.velocity.x = 0.0
                self.damage = self.scaled_damage(MUSHROOM_SPECIAL_DAMAGE)
                self.state = "special"
                self._attack_hit_connected = False
                self._special_sfx_played = False
                self.animator.play("special", restart=True)
            else:
                self.velocity.x = self.facing * MUSHROOM_APPROACH_SPEED * self.speed_multiplier
                self.state = "run"
                self.animator.play("run")
                self.animator.update(dt)
            self._move_physics(collision_rects, one_way_rects, dt)
        else:
            self.velocity.x = 0.0
            self.state = "idle"
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.play("idle")
            self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if not self.active or self._attack_hit_connected:
            return None
        if self.state == "melee" and self.animator.frame_index in (6, 7):
            width, height = 84, 84
            left = self.rect.right - 16 if self.facing > 0 else self.rect.left - width + 16
            return pygame.Rect(left, self.rect.bottom - height - 4, width, height)
        if self.state == "special" and self.animator.frame_index in (6, 7):
            width, height = 98, 90
            left = self.rect.right - 18 if self.facing > 0 else self.rect.left - width + 18
            return pygame.Rect(left, self.rect.bottom - height - 2, width, height)
        return None


class LevelThreeFlyingEye(Enemy):
    """Level 3 Flying Eye with close bite (Attack.png) and v1.2 whirlwind dive (Attack2.png)."""

    mob_key = "flying_eye"
    _animation_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(9.0),
        "flight": EnemyAnimationSpec(9.0),
        "attack": EnemyAnimationSpec(15.0, loop=False),
        "special": EnemyAnimationSpec(13.0, loop=False),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(9.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelThreeFlyingEye._animation_cache is None:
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
            LevelThreeFlyingEye._animation_cache = animations
        super().__init__(
            spawn,
            patrol_bounds,
            size=(FLYING_EYE_WIDTH, FLYING_EYE_HEIGHT),
            sprite_ground_sink=0,
            max_health=FLYING_EYE_MAX_HEALTH,
            damage=FLYING_EYE_DAMAGE,
            animator=EnemyAnimator(LevelThreeFlyingEye._animation_cache, self.SPECS, "idle"),
        )
        self.home = pygame.Vector2(spawn)
        self.melee_cooldown = 0.0
        self.special_cooldown = 0.9
        self.special_direction = pygame.Vector2(-1, 0)
        self.elapsed = 0.0
        self._attack_hit_connected = False
        self._special_sfx_played = False

    def _reset_behavior(self) -> None:
        self.home = self.spawn.copy()
        self.melee_cooldown = 0.0
        self.special_cooldown = 0.9
        self.special_direction = pygame.Vector2(-1, 0)
        self.elapsed = 0.0
        self.damage = self.scaled_damage(FLYING_EYE_DAMAGE)
        self._attack_hit_connected = False
        self._special_sfx_played = False

    def _die(self) -> None:
        if self._special_sfx_played:
            self._pending_sfx.append(("stop", "bat_spin"))
            self._special_sfx_played = False
        super()._die()

    def consume_active_attack(self) -> None:
        self._attack_hit_connected = True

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
            self.patrol_left,
            min(self.position.x, self.patrol_right - self.rect.width),
        )
        self.position.y = max(140.0, min(self.position.y, SCREEN_HEIGHT - 120.0))
        self.rect.topleft = (round(self.position.x), round(self.position.y))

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
        self.elapsed += dt
        self.melee_cooldown = max(0.0, self.melee_cooldown - dt)
        self.special_cooldown = max(0.0, self.special_cooldown - dt)

        if self.state == "hurt":
            self.velocity *= max(0.0, 1.0 - 8.0 * dt)
            self._move_floating(collision_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.damage = self.scaled_damage(FLYING_EYE_DAMAGE)
                self.animator.play("flight", restart=True)
            return

        delta = pygame.Vector2(
            player_rect.centerx - self.rect.centerx,
            player_rect.centery - self.rect.centery,
        )

        if self.state == "melee":
            self.velocity.update(0.0, 0.0)
            self._move_floating(collision_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.melee_cooldown = FLYING_EYE_MELEE_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("flight", restart=True)
            return

        if self.state == "special":
            if self.animator.frame_index <= 4:
                self.velocity.update(0.0, 0.0)
                self.facing = 1 if delta.x >= 0 else -1
                if delta.length_squared():
                    self.special_direction = delta.normalize()
            else:
                self.velocity = self.special_direction * FLYING_EYE_SPECIAL_SPEED * self.speed_multiplier
            self._move_floating(collision_rects, dt)
            finished = self.animator.update(dt)
            if self.animator.frame_index >= 5 and not self._special_sfx_played:
                self._special_sfx_played = True
                self._pending_sfx.append(("play", "bat_spin"))
            if finished:
                self.state = "idle"
                self.damage = self.scaled_damage(FLYING_EYE_DAMAGE)
                self.special_cooldown = FLYING_EYE_SPECIAL_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("flight", restart=True)
            return

        self.facing = 1 if delta.x >= 0 else -1
        self.animator.play("flight")
        distance = delta.length()
        if distance <= FLYING_EYE_DETECTION_RANGE:
            if distance <= FLYING_EYE_MELEE_RANGE and self.melee_cooldown <= 0.0:
                self.velocity.update(0.0, 0.0)
                self.damage = self.scaled_damage(FLYING_EYE_DAMAGE)
                self.state = "melee"
                self._attack_hit_connected = False
                self.animator.play("attack", restart=True)
                return
            if distance <= FLYING_EYE_SPECIAL_RANGE and self.special_cooldown <= 0.0:
                self.velocity.update(0.0, 0.0)
                self.damage = self.scaled_damage(FLYING_EYE_SPECIAL_DAMAGE)
                self.special_direction = (
                    delta.normalize() if delta.length_squared() else pygame.Vector2(self.facing, 0)
                )
                self.state = "special"
                self._attack_hit_connected = False
                self._special_sfx_played = False
                self.animator.play("special", restart=True)
                return
            if delta.length_squared():
                self.velocity = delta.normalize() * FLYING_EYE_CHASE_SPEED * self.speed_multiplier
            self._move_floating(collision_rects, dt)
            self.animator.update(dt)
        else:
            target_y = self.home.y + math.sin(self.elapsed * 1.8) * 18
            self.velocity.x = (self.home.x - self.position.x) * 0.8
            self.velocity.y = (target_y - self.position.y) * 0.8
            self._move_floating(collision_rects, dt)
            self.state = "idle"
            self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if not self.active or self._attack_hit_connected:
            return None
        if self.state == "melee" and self.animator.frame_index in (5, 6, 7):
            hitbox = self.rect.inflate(22, 16)
            hitbox.x += self.facing * 12
            return hitbox
        if self.state == "special" and self.animator.frame_index in (5, 6, 7):
            return self.rect.inflate(18, 22)
        return None


def create_level_three_enemies() -> list[Enemy]:
    """Populate Level 3 ossuary segments with increased enemy density and faster respawns."""
    enemies: list[Enemy] = [
        # Segment 1: (0, 670, 1050)
        Slime((420, 670 - SLIME_HEIGHT), (260, 620), "Blue"),
        Zombie((620, 670 - ZOMBIE_HEIGHT), (480, 960)),
        Goblin((780, 670 - GOBLIN_HEIGHT), (640, 1010)),
        # Segment 2: (1210, 620, 900)
        Slime((1420, 620 - SLIME_HEIGHT), (1250, 1680), "Green"),
        Goblin((1560, 620 - GOBLIN_HEIGHT), (1260, 1820)),
        LevelThreeMushroom((1840, 620 - MUSHROOM_HEIGHT), (1620, 2070)),
        LevelThreeFlyingEye((1720, 390), (1350, 2120)),
        # Segment 3: (2290, 670, 1000) — checkpoint at 2430
        LevelThreeFlyingEye((2700, 380), (2340, 3220)),
        Cultist((2780, 670 - CULTIST_HEIGHT), (2620, 2940)),
        Zombie((2920, 670 - ZOMBIE_HEIGHT), (2660, 3250)),
        Slime((3040, 670 - SLIME_HEIGHT), (2720, 3250), "Red"),
        # Segment 4: (3460, 590, 680)
        Goblin((3680, 590 - GOBLIN_HEIGHT), (3490, 4100)),
        Zombie((3820, 590 - ZOMBIE_HEIGHT), (3500, 4100)),
        Slime((3950, 590 - SLIME_HEIGHT), (3640, 4110), "Green"),
        LevelThreeFlyingEye((3780, 360), (3360, 4220)),
        # Segment 5: (4320, 670, 1000)
        Zombie((4520, 670 - ZOMBIE_HEIGHT), (4350, 4880)),
        Slime((4720, 670 - SLIME_HEIGHT), (4380, 5100), "Red"),
        Goblin((4800, 670 - GOBLIN_HEIGHT), (4420, 5240)),
        LevelThreeMushroom((4960, 670 - MUSHROOM_HEIGHT), (4700, 5280)),
        Cultist((5160, 670 - CULTIST_HEIGHT), (5000, 5290)),
        # Segment 6: (5500, 610, 720) — checkpoint at 5630
        Slime((5860, 610 - SLIME_HEIGHT), (5740, 6180), "Blue"),
        LevelThreeFlyingEye((5920, 360), (5540, 6200)),
        Goblin((6040, 610 - GOBLIN_HEIGHT), (5780, 6190)),
        # Segment 7: (6400, 670, 900)
        Slime((6580, 670 - SLIME_HEIGHT), (6430, 6920), "Red"),
        Goblin((6840, 670 - GOBLIN_HEIGHT), (6440, 7180)),
        LevelThreeFlyingEye((6860, 380), (6360, 7320)),
        LevelThreeMushroom((7060, 670 - MUSHROOM_HEIGHT), (6800, 7260)),
        # Segment 8: (7480, 600, 640)
        Slime((7620, 600 - SLIME_HEIGHT), (7510, 7950), "Green"),
        LevelThreeFlyingEye((7800, 350), (7480, 8120)),
        Goblin((7840, 600 - GOBLIN_HEIGHT), (7520, 8090)),
        Cultist((8010, 600 - CULTIST_HEIGHT), (7860, 8100)),
        FireSkull((1120, 320), (760, 1740)),
        FireSkull((3300, 300), (2800, 4050)),
        FireSkull((5400, 310), (4880, 6160)),
        FireSkull((7360, 300), (6780, 8060)),
        # Segment 9: (8290, 670, 710) — Mutant Toad boss arena & exit at 8800
    ]
    for enemy in enemies:
        enemy.respawn_delay = LEVEL_THREE_RESPAWN_DELAY
    return enemies
