"""Additional flying, ranged, and infernal enemies shared across levels."""

from pathlib import Path
import math

import pygame

from enemy import Enemy, EnemyAnimationSpec, EnemyAnimator


def _folder_frames(
    folder: Path, target_size: tuple[int, int]
) -> list[pygame.Surface]:
    paths = sorted(folder.glob("*.png"))
    if not paths:
        raise FileNotFoundError(f"No animation frames found in {folder}")
    return [
        pygame.transform.scale(
            pygame.image.load(path).convert_alpha(), target_size
        )
        for path in paths
    ]


class FlyingHunter(Enemy):
    """Shared hovering, pursuit, and diving behavior."""

    def __init__(
        self,
        spawn: tuple[int, int],
        patrol_bounds: tuple[int, int],
        *,
        animations: dict[str, list[pygame.Surface]],
        specs: dict[str, EnemyAnimationSpec],
        size: tuple[int, int],
        max_health: int,
        damage: int,
        chase_speed: float,
        dive_speed: float,
        detection_range: float,
        dive_range: float,
        attack_cooldown: float,
    ) -> None:
        super().__init__(
            spawn,
            patrol_bounds,
            size=size,
            sprite_ground_sink=0,
            max_health=max_health,
            damage=damage,
            animator=EnemyAnimator(animations, specs, "idle"),
        )
        self.home = pygame.Vector2(spawn)
        self.chase_speed = chase_speed
        self.dive_speed = dive_speed
        self.detection_range = detection_range
        self.dive_range = dive_range
        self.attack_cooldown_duration = attack_cooldown
        self.attack_cooldown = 0.4
        self.attack_remaining = 0.0
        self.elapsed = 0.0
        self._attack_hit_connected = False

    def _reset_behavior(self) -> None:
        self.attack_cooldown = 0.4
        self.attack_remaining = 0.0
        self.elapsed = 0.0
        self._attack_hit_connected = False

    def _move_flying(
        self, collision_rects: list[pygame.Rect], dt: float
    ) -> None:
        previous = self.position.copy()
        self.position += self.velocity * dt
        self.rect.topleft = (round(self.position.x), round(self.position.y))
        if any(self.rect.colliderect(obstacle) for obstacle in collision_rects):
            self.position = previous
            self.rect.topleft = (round(previous.x), round(previous.y))
            self.velocity *= -0.35

        if self.rect.left < self.patrol_left:
            self.rect.left = self.patrol_left
            self.position.x = float(self.rect.x)
            self.velocity.x = abs(self.velocity.x)
        elif self.rect.right > self.patrol_right:
            self.rect.right = self.patrol_right
            self.position.x = float(self.rect.x)
            self.velocity.x = -abs(self.velocity.x)

        upper = max(70.0, self.home.y - 190.0)
        lower = self.home.y + 190.0
        if self.rect.top < upper:
            self.rect.top = round(upper)
            self.position.y = float(self.rect.y)
            self.velocity.y = abs(self.velocity.y)
        elif self.rect.top > lower:
            self.rect.top = round(lower)
            self.position.y = float(self.rect.y)
            self.velocity.y = -abs(self.velocity.y)
        self.grounded = False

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
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)

        if self.state == "hurt":
            self.velocity *= max(0.0, 1.0 - 5.0 * dt)
            self._move_flying(collision_rects, dt)
            if self.animator.update(dt):
                self.state = "idle"
                self.animator.play("idle", restart=True)
            return

        if self.state == "attack":
            self.attack_remaining -= dt
            self._move_flying(collision_rects, dt)
            self.animator.update(dt)
            if self.attack_remaining <= 0.0:
                self.state = "idle"
                self.velocity.update(0.0, 0.0)
                self.attack_cooldown = self.attack_cooldown_duration
                self.animator.play("idle", restart=True)
            return

        target = pygame.Vector2(player_rect.center)
        delta = target - pygame.Vector2(self.rect.center)
        distance = delta.length()
        if (
            distance <= self.dive_range
            and self.attack_cooldown <= 0.0
            and delta.length_squared()
        ):
            self.facing = 1 if delta.x >= 0 else -1
            self.velocity = delta.normalize() * (self.dive_speed * self.speed_multiplier)
            self.state = "attack"
            self.attack_remaining = 0.56
            self._attack_hit_connected = False
            self.animator.play("attack", restart=True)
        elif distance <= self.detection_range and delta.length_squared():
            self.facing = 1 if delta.x >= 0 else -1
            self.velocity = delta.normalize() * (self.chase_speed * self.speed_multiplier)
            self.animator.play("flight")
        else:
            hover_target = self.home + pygame.Vector2(
                math.sin(self.elapsed * 0.9) * 70.0,
                math.sin(self.elapsed * 1.8) * 18.0,
            )
            home_delta = hover_target - self.position
            self.velocity = home_delta * 0.8
            if abs(self.velocity.x) > 2.0:
                self.facing = 1 if self.velocity.x >= 0 else -1
            self.animator.play("idle")
        self._move_flying(collision_rects, dt)
        self.animator.update(dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if (
            not self.active
            or self.state != "attack"
            or self._attack_hit_connected
        ):
            return None
        return self.rect.inflate(12, 10)

    def consume_active_attack(self) -> None:
        self._attack_hit_connected = True


class FireSkull(FlyingHunter):
    mob_key = "fire_skull"
    _cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(9.0),
        "flight": EnemyAnimationSpec(12.0),
        "attack": EnemyAnimationSpec(16.0),
        "hurt": EnemyAnimationSpec(16.0, loop=False),
        "death": EnemyAnimationSpec(10.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if FireSkull._cache is None:
            frames = _folder_frames(
                Path("animations/enemy/Fire-Skull-Files/Sprites/Fire"),
                (96, 112),
            )
            FireSkull._cache = {
                "idle": frames,
                "flight": frames,
                "attack": frames,
                "hurt": list(reversed(frames[:4])),
                "death": list(reversed(frames)),
            }
        super().__init__(
            spawn,
            patrol_bounds,
            animations=FireSkull._cache,
            specs=self.SPECS,
            size=(48, 58),
            max_health=55,
            damage=11,
            chase_speed=145.0,
            dive_speed=360.0,
            detection_range=520.0,
            dive_range=290.0,
            attack_cooldown=1.35,
        )


class Crow(FlyingHunter):
    mob_key = "crow"
    _cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(7.0),
        "flight": EnemyAnimationSpec(13.0),
        "attack": EnemyAnimationSpec(16.0),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(9.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Crow._cache is None:
            root = Path("animations/enemy/crow/Sprites")
            idle = _folder_frames(root / "idle", (96, 96))
            flight = _folder_frames(root / "fly", (96, 96))
            front = _folder_frames(root / "front", (96, 96))
            Crow._cache = {
                # The source artwork faces left; EnemyAnimator expects its
                # unflipped frames to face right.
                "idle": [pygame.transform.flip(frame, True, False) for frame in idle],
                "flight": [pygame.transform.flip(frame, True, False) for frame in flight],
                "attack": [pygame.transform.flip(frame, True, False) for frame in front],
                "hurt": [
                    pygame.transform.flip(frame, True, False)
                    for frame in reversed(idle)
                ],
                "death": [
                    pygame.transform.flip(frame, True, False)
                    for frame in reversed(front)
                ],
            }
        super().__init__(
            spawn,
            patrol_bounds,
            animations=Crow._cache,
            specs=self.SPECS,
            size=(42, 34),
            max_health=35,
            damage=8,
            chase_speed=165.0,
            dive_speed=410.0,
            detection_range=460.0,
            dive_range=260.0,
            attack_cooldown=1.15,
        )


class Dragon(FlyingHunter):
    mob_key = "dragon"
    _cache: dict[str, list[pygame.Surface]] | None = None
    SPECS = {
        "idle": EnemyAnimationSpec(8.0),
        "flight": EnemyAnimationSpec(8.0),
        "attack": EnemyAnimationSpec(11.0, loop=False),
        "tail": EnemyAnimationSpec(13.0, loop=False),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(8.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if Dragon._cache is None:
            root = Path(
                "animations/enemy/Grotto-escape-2-boss-dragon/sprites"
            )
            idle = _folder_frames(root / "idle", (288, 128))
            breath = _folder_frames(root / "breath", (288, 128))
            tail = _folder_frames(root / "tail", (288, 128))
            # The dragon sheets face left. Normalize them to the right-facing
            # convention used by the shared animator and attack hitboxes.
            idle = [pygame.transform.flip(frame, True, False) for frame in idle]
            breath = [pygame.transform.flip(frame, True, False) for frame in breath]
            tail = [pygame.transform.flip(frame, True, False) for frame in tail]
            Dragon._cache = {
                "idle": idle,
                "flight": idle,
                "attack": breath,
                "tail": tail,
                "hurt": list(reversed(idle[:4])),
                "death": list(reversed(tail)),
            }
        super().__init__(
            spawn,
            patrol_bounds,
            animations=Dragon._cache,
            specs=self.SPECS,
            size=(104, 58),
            max_health=140,
            damage=15,
            chase_speed=105.0,
            dive_speed=250.0,
            detection_range=650.0,
            dive_range=330.0,
            attack_cooldown=1.8,
        )

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        # Breath attacks are cast from the air rather than used as a dive.
        if self.state == "attack":
            self.velocity.update(0.0, 0.0)
        super().update(player_rect, collision_rects, one_way_rects, dt)

    @property
    def active_attack_hitbox(self) -> pygame.Rect | None:
        if not self.active or self._attack_hit_connected:
            return None
        if self.state == "attack" and self.animator.frame_index in (3, 4, 5):
            width, height = 176, 62
            left = (
                self.rect.right - 10
                if self.facing > 0
                else self.rect.left - width + 10
            )
            return pygame.Rect(left, self.rect.centery - 34, width, height)
        return None


class HellFireball:
    _frames: list[pygame.Surface] | None = None

    def __init__(
        self,
        origin: pygame.Vector2,
        target: pygame.Vector2,
        damage: int,
        *,
        speed: float = 330.0,
    ) -> None:
        if HellFireball._frames is None:
            HellFireball._frames = _folder_frames(
                Path("animations/enemy/Hell-Beast-Files/Fireball/Sprites"),
                (57, 48),
            )
        direction = target - origin
        if not direction.length_squared():
            direction.x = 1.0
        self.velocity = direction.normalize() * speed
        self.position = origin.copy()
        self.rect = pygame.Rect(0, 0, 30, 26)
        self.rect.center = (round(origin.x), round(origin.y))
        self.damage = damage
        self.elapsed = 0.0
        self.alive = True

    def update(self, collision_rects: list[pygame.Rect], dt: float) -> None:
        if not self.alive:
            return
        self.elapsed += dt
        self.position += self.velocity * dt
        self.rect.center = (round(self.position.x), round(self.position.y))
        if self.elapsed >= 3.0 or any(
            self.rect.colliderect(obstacle) for obstacle in collision_rects
        ):
            self.alive = False

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        if not self.alive or HellFireball._frames is None:
            return
        image = HellFireball._frames[
            int(self.elapsed * 15.0) % len(HellFireball._frames)
        ]
        if self.velocity.x < 0:
            image = pygame.transform.flip(image, True, False)
        surface.blit(
            image,
            image.get_rect(
                center=(self.rect.centerx - camera_x, self.rect.centery - camera_y)
            ),
        )


class HellBeast(Enemy):
    mob_key = "hell_beast"
    _cache: dict[str, list[pygame.Surface]] | None = None
    projectile_explodes_on_hit = True
    SPECS = {
        "idle": EnemyAnimationSpec(7.0),
        "attack": EnemyAnimationSpec(10.0, loop=False),
        "hurt": EnemyAnimationSpec(12.0, loop=False),
        "death": EnemyAnimationSpec(8.0, loop=False),
    }

    def __init__(self, spawn: tuple[int, int], patrol_bounds: tuple[int, int]) -> None:
        if HellBeast._cache is None:
            root = Path("animations/enemy/Hell-Beast-Files")
            HellBeast._cache = {
                "idle": _folder_frames(root / "Idle" / "Sprites", (120, 240)),
                "attack": _folder_frames(
                    root / "Breath" / "Sprites", (120, 240)
                ),
                "hurt": _folder_frames(root / "Burn" / "Sprites", (120, 240))[:4],
                "death": _folder_frames(root / "Burn" / "Sprites", (120, 240)),
            }
        super().__init__(
            spawn,
            patrol_bounds,
            size=(58, 104),
            sprite_ground_sink=4,
            max_health=120,
            damage=13,
            animator=EnemyAnimator(HellBeast._cache, self.SPECS, "idle"),
        )
        self.attack_cooldown = 0.6
        self.projectile: HellFireball | None = None
        self.projectile_fired = False

    def _reset_behavior(self) -> None:
        self.attack_cooldown = 0.6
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
        self.attack_cooldown = max(0.0, self.attack_cooldown - dt)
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
            if self.animator.frame_index >= 1 and not self.projectile_fired:
                origin = pygame.Vector2(
                    self.rect.centerx + self.facing * 34,
                    self.rect.centery - 20,
                )
                self.projectile = HellFireball(
                    origin,
                    pygame.Vector2(player_rect.center),
                    self.scaled_damage(self.base_damage),
                    speed=330.0 * self.speed_multiplier,
                )
                self.projectile_fired = True
            if self.animator.update(dt):
                self.state = "idle"
                self.attack_cooldown = 2.15
                self.animator.play("idle", restart=True)
            return

        delta_x = player_rect.centerx - self.rect.centerx
        vertical_overlap = abs(player_rect.centery - self.rect.centery) < 190
        if (
            abs(delta_x) <= 650
            and vertical_overlap
            and self.attack_cooldown <= 0.0
            and self.projectile is None
        ):
            self.facing = 1 if delta_x >= 0 else -1
            self.state = "attack"
            self.projectile_fired = False
            self.animator.play("attack", restart=True)
        else:
            self.velocity.x = 0.0
            self._move_physics(collision_rects, one_way_rects, dt)
            self.animator.play("idle")
            self.animator.update(dt)

    @property
    def active_attack_hitboxes(self) -> list[tuple[pygame.Rect, int, str]]:
        if self.projectile is None or not self.projectile.alive:
            return []
        return [(self.projectile.rect, self.projectile.damage, "projectile")]

    def consume_active_attack_kind(self, kind: str) -> None:
        if kind == "projectile" and self.projectile is not None:
            self.projectile.alive = False

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        super().draw(surface, camera_x, camera_y)
        if self.projectile is not None:
            self.projectile.draw(surface, camera_x, camera_y)
