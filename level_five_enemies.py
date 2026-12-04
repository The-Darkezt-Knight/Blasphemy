"""Level 5 enemies: all skills enabled, increased damage, and 10s respawn rate."""

from pathlib import Path

import pygame

from enemy import Enemy, EnemyAnimationSpec, EnemyAnimator, Slime, Toad
from level_four_enemies import (
    AnimatedEnemyProjectile,
    LevelFourFlyingEye,
    LevelFourGoblin,
    LevelFourMushroom,
    LevelFourSkeleton,
)
from level_three_enemies import _load_fantasy_base_animations
from level_two_enemies import Cultist, Zombie, _grid_row
from new_enemies import Crow, Dragon, FireSkull, HellBeast
from settings import (
    CULTIST_HEIGHT,
    GOBLIN_BOMB_COOLDOWN,
    GOBLIN_BOMB_DAMAGE,
    GOBLIN_HEIGHT,
    GOBLIN_SPRITE_SIZE,
    LEVEL_FIVE_DAMAGE_MULTIPLIER,
    LEVEL_FIVE_RESPAWN_DELAY,
    MUSHROOM_HEIGHT,
    SKELETON_DAMAGE,
    SKELETON_HEIGHT,
    SKELETON_SPECIAL_COOLDOWN,
    SKELETON_SPECIAL_DAMAGE,
    SKELETON_SPRITE_SIZE,
    SLIME_HEIGHT,
    TOAD_HEIGHT,
    ZOMBIE_HEIGHT,
)


class LevelFiveGoblin(LevelFourGoblin):
    """Goblin with v1 dagger slash, v1.2 flip lunge (Attack2), and v1.3 bomb throw (Attack3)."""

    _v3_cache: dict[str, list[pygame.Surface]] | None = None
    projectile_explodes_on_hit = True
    SPECS = {
        **LevelFourGoblin.SPECS,
        "ranged": EnemyAnimationSpec(14.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFiveGoblin._v3_cache is None:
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
            animations["ranged"] = _grid_row(
                Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Goblin/Attack3.png"),
                (150, 150),
                0,
                range(12),
                GOBLIN_SPRITE_SIZE,
            )
            LevelFiveGoblin._v3_cache = animations
        super().__init__(spawn, patrol_bounds)
        self.animator = EnemyAnimator(LevelFiveGoblin._v3_cache, self.SPECS, "idle")
        self.bomb_cooldown = 0.2
        self.projectile: AnimatedEnemyProjectile | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.bomb_cooldown = 0.2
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

        self.bomb_cooldown = max(0.0, self.bomb_cooldown - dt)
        if self.state == "ranged":
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            if self.animator.frame_index >= 10 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 20,
                    self.rect.centery - 16,
                )
                dx = max(90.0, min(420.0, abs(player_rect.centerx - origin.x)))
                vy = -340.0
                flight_time = max(0.55, 2.0 * abs(vy) / 720.0)
                vx = self.facing * (dx / flight_time)
                self.projectile = AnimatedEnemyProjectile(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.3)/Goblin/Bomb_sprite.png"),
                    (100, 100),
                    (106, 106),
                    loop_count=12,
                    origin=origin,
                    target=pygame.Vector2(player_rect.center),
                    speed=0.0,
                    damage=self.scaled_damage(GOBLIN_BOMB_DAMAGE),
                    hitbox_size=(28, 28),
                    gravity=720.0,
                    velocity_override=pygame.Vector2(vx, vy),
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.bomb_cooldown = GOBLIN_BOMB_COOLDOWN
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 160
        if (
            self.state in ("idle", "run")
            and 150 <= abs(delta_x) <= 450
            and vertical_overlap
            and self.bomb_cooldown <= 0.0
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


class LevelFiveSkeleton(LevelFourSkeleton):
    """Skeleton with slash (Attack), Shield, overhead cleave (v1.2 Attack2), and Sword wave (v1.3)."""

    _v5_cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        **LevelFourSkeleton.SPECS,
        "special": EnemyAnimationSpec(14.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if LevelFiveSkeleton._v5_cache is None:
            root = Path("animations/enemy/Monsters_Creatures_Fantasy/Skeleton")
            animations = {
                "idle": _grid_row(root / "Idle.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "walk": _grid_row(root / "Walk.png", (150, 150), 0, range(4), SKELETON_SPRITE_SIZE),
                "attack": _grid_row(root / "Attack.png", (150, 150), 0, range(8), SKELETON_SPRITE_SIZE),
                "special": _grid_row(
                    Path("animations/enemy/Monster_Creatures_Fantasy(Version 1.2)/Skeleton/Attack2.png"),
                    (150, 150),
                    0,
                    range(8),
                    SKELETON_SPRITE_SIZE,
                ),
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
            LevelFiveSkeleton._v5_cache = animations
        super().__init__(spawn, patrol_bounds)
        self.animator = EnemyAnimator(LevelFiveSkeleton._v5_cache, self.SPECS, "idle")
        self.special_cooldown = 0.7

    def _reset_behavior(self) -> None:
        super()._reset_behavior()
        self.special_cooldown = 0.7

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        if not self.active:
            if self.projectile is not None:
                self.projectile.update(collision_rects, dt)
                if not self.projectile.alive:
                    self.projectile = None
            self._update_dead(collision_rects, one_way_rects, dt)
            return

        self.special_cooldown = max(0.0, self.special_cooldown - dt)
        if self.state == "special":
            if self.projectile is not None:
                self.projectile.update(collision_rects, dt)
                if not self.projectile.alive:
                    self.projectile = None
            self.velocity.x = (
                self.facing * 125.0 * self.speed_multiplier
                if self.animator.frame_index == 6
                else 0.0
            )
            self._move_physics(collision_rects, one_way_rects, dt)
            finished = self.animator.update(dt)
            if self.animator.frame_index >= 6 and not self._attack_sfx_played:
                self._attack_sfx_played = True
                self._pending_sfx.append(("play", "enemy_sword_slash"))
            if finished:
                self.state = "idle"
                self.damage = self.scaled_damage(SKELETON_DAMAGE)
                self.special_cooldown = SKELETON_SPECIAL_COOLDOWN
                self._attack_hit_connected = False
                self.animator.play("idle", restart=True)
            return

        if self.state in ("idle", "walk"):
            delta_x = player_rect.centerx - self.rect.centerx
            vertical_overlap = abs(player_rect.centery - self.rect.centery) < 125
            if (
                abs(delta_x) <= 135
                and vertical_overlap
                and self.special_cooldown <= 0.0
            ):
                self.facing = 1 if delta_x >= 0 else -1
                self.velocity.x = 0.0
                self.damage = self.scaled_damage(SKELETON_SPECIAL_DAMAGE)
                self.state = "special"
                self._attack_hit_connected = False
                self._attack_sfx_played = False
                self.animator.play("special", restart=True)
                return

        super().update(player_rect, collision_rects, one_way_rects, dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if (
            self.active
            and self.state == "special"
            and not self._attack_hit_connected
            and self.animator.frame_index in (6, 7)
        ):
            width, height = 104, 102
            left = self.rect.right - 14 if self.facing > 0 else self.rect.left - width + 14
            return pygame.Rect(left, self.rect.bottom - height - 2, width, height)
        return super().active_attack_hitbox

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        hits = super().active_attack_hitboxes
        if (
            self.active
            and self.state == "special"
            and not self._attack_hit_connected
            and self.animator.frame_index in (6, 7)
        ):
            width, height = 104, 102
            left = self.rect.right - 14 if self.facing > 0 else self.rect.left - width + 14
            hits.append(
                (
                    pygame.Rect(left, self.rect.bottom - height - 2, width, height),
                    self.scaled_damage(SKELETON_SPECIAL_DAMAGE),
                    "body",
                )
            )
        return hits


def create_level_five_enemies() -> list[Enemy]:
    """Populate Crimson Catacombs with all enemy types, all skills, scaled damage, and 10s respawns."""
    enemies: list[Enemy] = [
        # Segment 1: (0, 670, 1060) — spawn at 120
        Slime((350, 670 - SLIME_HEIGHT), (250, 620), "Blue"),
        Toad((580, 670 - TOAD_HEIGHT), (360, 840)),
        LevelFiveGoblin((820, 670 - GOBLIN_HEIGHT), (600, 1020)),
        LevelFourFlyingEye((900, 390), (460, 1100)),
        # Segment 2: (1240, 630, 880)
        Slime((1380, 630 - SLIME_HEIGHT), (1270, 1660), "Green"),
        Zombie((1600, 630 - ZOMBIE_HEIGHT), (1320, 1900)),
        LevelFiveSkeleton((1860, 630 - SKELETON_HEIGHT), (1540, 2080)),
        LevelFourFlyingEye((1700, 355), (1240, 2120)),
        # Segment 3: (2300, 570, 820) — checkpoint at 2460
        Slime((2660, 570 - SLIME_HEIGHT), (2560, 2920), "Red"),
        Cultist((2820, 570 - CULTIST_HEIGHT), (2620, 3000)),
        LevelFiveGoblin((2960, 570 - GOBLIN_HEIGHT), (2580, 3080)),
        LevelFourMushroom((2740, 570 - MUSHROOM_HEIGHT), (2560, 3080)),
        # Segment 4: (3300, 660, 960)
        Toad((3470, 660 - TOAD_HEIGHT), (3330, 3800)),
        LevelFiveSkeleton((3720, 660 - SKELETON_HEIGHT), (3420, 4080)),
        Zombie((3920, 660 - ZOMBIE_HEIGHT), (3540, 4200)),
        Slime((4100, 660 - SLIME_HEIGHT), (3800, 4220), "Blue"),
        LevelFourFlyingEye((3800, 360), (3300, 4260)),
        # Segment 5: (4440, 580, 720)
        Slime((4580, 580 - SLIME_HEIGHT), (4470, 4880), "Green"),
        LevelFiveGoblin((4780, 580 - GOBLIN_HEIGHT), (4500, 5100)),
        Cultist((4980, 580 - CULTIST_HEIGHT), (4800, 5120)),
        LevelFourFlyingEye((4800, 340), (4420, 5160)),
        # Segment 6: (5340, 670, 980)
        LevelFourMushroom((5540, 670 - MUSHROOM_HEIGHT), (5370, 5890)),
        Zombie((5740, 670 - ZOMBIE_HEIGHT), (5400, 6120)),
        LevelFiveSkeleton((5960, 670 - SKELETON_HEIGHT), (5640, 6280)),
        Slime((6140, 670 - SLIME_HEIGHT), (5840, 6280), "Red"),
        LevelFourFlyingEye((5850, 360), (5340, 6320)),
        # Segment 7: (6500, 610, 810) — checkpoint at 6660
        Toad((6860, 610 - TOAD_HEIGHT), (6760, 7180)),
        LevelFiveGoblin((7020, 610 - GOBLIN_HEIGHT), (6780, 7270)),
        Cultist((7180, 610 - CULTIST_HEIGHT), (6940, 7270)),
        LevelFourFlyingEye((6940, 340), (6500, 7300)),
        # Wide final arena: (7490, 600, 1910)
        Slime((7630, 600 - SLIME_HEIGHT), (7520, 7940), "Blue"),
        LevelFourMushroom((7840, 600 - MUSHROOM_HEIGHT), (7560, 8220)),
        LevelFiveSkeleton((8060, 600 - SKELETON_HEIGHT), (7640, 8270)),
        LevelFourFlyingEye((7900, 360), (7480, 8300)),
        # Exit-side defenders — exit at 9160
        Slime((8600, 600 - SLIME_HEIGHT), (8520, 8960), "Red"),
        LevelFiveGoblin((8760, 600 - GOBLIN_HEIGHT), (8540, 9060)),
        LevelFourMushroom((8880, 600 - MUSHROOM_HEIGHT), (8560, 9100)),
        LevelFiveSkeleton((9000, 600 - SKELETON_HEIGHT), (8600, 9120)),
        LevelFourFlyingEye((8860, 340), (8480, 9240)),
        FireSkull((1160, 300), (620, 1840)),
        FireSkull((4320, 290), (3680, 5020)),
        FireSkull((7380, 300), (6740, 8040)),
        Dragon((3160, 260), (2500, 4260)),
        Dragon((8060, 260), (7440, 9100)),
        HellBeast((2020, 630 - 104), (1940, 2110)),
        HellBeast((6300, 670 - 104), (6220, 6480)),
        HellBeast((9140, 600 - 104), (9060, 9340)),
        Crow((2640, 315), (2240, 3120)),
        Crow((5360, 310), (4900, 5900)),
        Crow((7160, 315), (6600, 7600)),
    ]
    for enemy in enemies:
        enemy.respawn_delay = LEVEL_FIVE_RESPAWN_DELAY
        enemy.apply_damage_multiplier(LEVEL_FIVE_DAMAGE_MULTIPLIER)
    return enemies
