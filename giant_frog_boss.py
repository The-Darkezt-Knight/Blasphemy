"""Mutant Toad boss encounter guarding the Level 3 exit."""

from dataclasses import dataclass
from pathlib import Path
import math
import random

import pygame

from effects import AnimatedEffect, load_boss_death_frames
from settings import (
    GIANT_FROG_CHARGE_INTERVAL,
    GIANT_FROG_CONTACT_DAMAGE,
    GIANT_FROG_DEATH_DURATION,
    GIANT_FROG_HEIGHT,
    GIANT_FROG_HIGH_JUMP_INTERVAL,
    GIANT_FROG_HIGH_JUMP_SPEED,
    GIANT_FROG_HIGH_LEAP_SPEED_X,
    GIANT_FROG_HIT_FLASH_DURATION,
    GIANT_FROG_INTRO_DROP_SPEED,
    GIANT_FROG_JUMP_COOLDOWN,
    GIANT_FROG_MAX_HEALTH,
    GIANT_FROG_MAX_LEAP_SPEED_X,
    GIANT_FROG_SLAM_DAMAGE,
    GIANT_FROG_SMALL_JUMP_SPEED,
    GIANT_FROG_SPAWN_X,
    GIANT_FROG_SPRITE_SIZE,
    GIANT_FROG_TRIGGER_X,
    GIANT_FROG_WAVE_DAMAGE,
    GIANT_FROG_WAVE_SPEED,
    GIANT_FROG_WIDTH,
    GRAVITY,
    MAX_FALL_SPEED,
    PIT_DEATH_Y,
    SCREEN_WIDTH,
)


ANIMATION_FPS = 10.0


def _load_strip(
    path: Path, frame_count: int, frame_size: tuple[int, int]
) -> list[pygame.Surface]:
    sheet = pygame.image.load(path).convert_alpha()
    frame_width, frame_height = frame_size
    if sheet.get_size() != (frame_count * frame_width, frame_height):
        raise ValueError(
            f"Unexpected Mutant Toad sheet size {sheet.get_size()} for {path}"
        )
    return [
        pygame.transform.scale(
            sheet.subsurface(
                pygame.Rect(index * frame_width, 0, frame_width, frame_height)
            ).copy(),
            GIANT_FROG_SPRITE_SIZE,
        )
        for index in range(frame_count)
    ]


@dataclass
class FrogParticle:
    position: pygame.Vector2
    velocity: pygame.Vector2
    color: tuple[int, int, int]
    radius: float
    lifetime: float
    elapsed: float = 0.0

    @property
    def alive(self) -> bool:
        return self.elapsed < self.lifetime

    def update(self, dt: float) -> None:
        self.elapsed += dt
        self.velocity.y += 520.0 * dt
        self.position += self.velocity * dt

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        ratio = max(0.0, 1.0 - self.elapsed / self.lifetime)
        radius = max(1, round(self.radius * ratio))
        color = (*self.color, round(210 * ratio))
        layer = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(layer, color, (radius + 2, radius + 2), radius)
        surface.blit(
            layer,
            layer.get_rect(
                center=(
                    round(self.position.x - camera_x),
                    round(self.position.y - camera_y),
                )
            ),
        )


class FrogShockwave:
    def __init__(
        self,
        origin_x: int,
        ground_y: int,
        direction: int,
        *,
        speed: float = GIANT_FROG_WAVE_SPEED,
    ) -> None:
        self.position_x = float(origin_x)
        self.ground_y = ground_y
        self.direction = direction
        self.speed = speed
        self.rect = pygame.Rect(0, 0, 76, 28)
        self.rect.midbottom = (origin_x, ground_y)
        self.elapsed = 0.0
        self.alive = True

    def update(
        self,
        ground_segments: list[pygame.Rect],
        collision_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        self.elapsed += dt
        self.position_x += self.direction * self.speed * dt
        self.rect.centerx = round(self.position_x)
        supported = any(
            segment.left <= self.rect.centerx <= segment.right
            and abs(segment.top - self.ground_y) <= 8
            for segment in ground_segments
        )
        blocked = any(
            obstacle not in ground_segments
            and obstacle.colliderect(self.rect)
            for obstacle in collision_rects
        )
        if self.elapsed >= 1.8 or not supported or blocked:
            self.alive = False

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        center_x = self.rect.centerx - camera_x
        bottom = self.ground_y - camera_y
        layer = pygame.Surface((110, 54), pygame.SRCALPHA)
        points = (
            (8, 46),
            (26, 25),
            (42, 37),
            (56, 8),
            (70, 36),
            (87, 22),
            (102, 46),
        )
        pygame.draw.polygon(layer, (246, 76, 56, 90), points)
        pygame.draw.lines(layer, (255, 188, 88, 230), False, points, width=4)
        surface.blit(layer, layer.get_rect(midbottom=(center_x, bottom + 4)))


class GiantFrog:
    """The Mutant Toad boss, retaining the Level 3 hopping encounter."""

    _cached_assets: tuple[dict[str, list[pygame.Surface]], int] | None = None
    mob_key = "giant_frog"
    name = "Mutant Toad"
    hud_color = (225, 67, 78)
    exit_prompt = "Defeat the Mutant Toad to unlock the ossuary exit!"

    def __init__(self) -> None:
        if GiantFrog._cached_assets is None:
            root = Path("animations/enemy/mutant-toad/Spritesheets")
            idle = _load_strip(root / "mutant-toad-idle.png", 4, (80, 64))
            jump = _load_strip(root / "mutant-toad-jump.png", 4, (80, 64))
            attack = _load_strip(root / "mutant-toad-attack.png", 3, (80, 64))
            animations = {
                "idle": idle,
                "jump": jump,
                "charge": [*idle, *attack],
                "attack": attack,
                "hit": list(reversed(attack)),
            }
            visible_bottom = max(
                frame.get_bounding_rect(min_alpha=4).bottom
                for frames in animations.values()
                for frame in frames
            )
            GiantFrog._cached_assets = animations, visible_bottom
        self.animations, self.visible_bottom = GiantFrog._cached_assets

        self.rect = pygame.Rect(0, 0, GIANT_FROG_WIDTH, GIANT_FROG_HEIGHT)
        self.position = pygame.Vector2()
        self.velocity = pygame.Vector2()
        self.max_health = GIANT_FROG_MAX_HEALTH
        self.health = self.max_health
        self.damage = GIANT_FROG_CONTACT_DAMAGE
        self.damage_multiplier = 1.0
        self.speed_multiplier = 1.0

        self.phase = "waiting"
        self.combat_state = "idle"
        self.active = False
        self.visible = False
        self.defeated = False
        self.grounded = False
        self.landed_on_one_way = False
        self.facing = -1

        self.animation_name = "idle"
        self.frame_position = 0.0
        self.jump_count = 0
        self.action_count = 0
        self.jump_cooldown_remaining = GIANT_FROG_JUMP_COOLDOWN
        self.intro_pause_remaining = 0.0
        self.charge_fired = False
        self.hit_animation_remaining = 0.0
        self.death_remaining = 0.0
        self.slam_hitbox_remaining = 0.0
        self.shake_remaining = 0.0
        self.last_hit_attack_id: int | None = None
        self.shockwaves: list[FrogShockwave] = []
        self.particles: list[FrogParticle] = []
        self.death_effect: AnimatedEffect | None = None
        self.rng = random.Random(402)

    def apply_dev_stats(self, stats: object) -> None:
        self.max_health = max(1, int(stats.health))
        self.health = self.max_health
        self.damage_multiplier = max(0.05, float(stats.attack_multiplier))
        self.damage = max(1, round(GIANT_FROG_CONTACT_DAMAGE * self.damage_multiplier))
        self.speed_multiplier = max(0.05, float(stats.speed_multiplier))

    def _scaled_damage(self, base: int) -> int:
        return max(1, round(base * self.damage_multiplier))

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
        if self.phase != "active" or not self.active:
            return None
        if self.combat_state == "jumping":
            return self.rect.inflate(8, 4)
        return None

    @property
    def active_attacks(self) -> tuple[tuple[pygame.Rect, int], ...]:
        attacks: list[tuple[pygame.Rect, int]] = []
        contact = self.contact_hitbox
        if contact is not None:
            attacks.append((contact, self._scaled_damage(GIANT_FROG_CONTACT_DAMAGE)))
        if self.slam_hitbox_remaining > 0.0:
            attacks.append(
                (self.rect.inflate(115, 34), self._scaled_damage(GIANT_FROG_SLAM_DAMAGE))
            )
        wave_damage = self._scaled_damage(GIANT_FROG_WAVE_DAMAGE)
        attacks.extend(
            (wave.rect, wave_damage)
            for wave in self.shockwaves
            if wave.alive
        )
        return tuple(attacks)

    @property
    def camera_shake_offset(self) -> tuple[int, int]:
        if self.shake_remaining <= 0.0:
            return (0, 0)
        strength = min(1.0, self.shake_remaining / 0.34)
        pulse = self.shake_remaining * 92.0
        return (
            round(math.sin(pulse) * 9 * strength),
            round(math.cos(pulse * 1.31) * 6 * strength),
        )

    def reset(self) -> None:
        self.health = self.max_health
        self.phase = "waiting"
        self.combat_state = "idle"
        self.active = False
        self.visible = False
        self.defeated = False
        self.grounded = False
        self.landed_on_one_way = False
        self.velocity.update(0.0, 0.0)
        self.animation_name = "idle"
        self.frame_position = 0.0
        self.jump_count = 0
        self.action_count = 0
        self.jump_cooldown_remaining = GIANT_FROG_JUMP_COOLDOWN
        self.intro_pause_remaining = 0.0
        self.charge_fired = False
        self.hit_animation_remaining = 0.0
        self.death_remaining = 0.0
        self.slam_hitbox_remaining = 0.0
        self.shake_remaining = 0.0
        self.last_hit_attack_id = None
        self.shockwaves.clear()
        self.particles.clear()
        self.death_effect = None

    def check_trigger(self, player_rect: pygame.Rect, camera_y: int) -> bool:
        if self.phase != "waiting" or player_rect.centerx < GIANT_FROG_TRIGGER_X:
            return False
        self.phase = "intro_drop"
        self.combat_state = "jumping"
        self.visible = True
        self.active = False
        self.grounded = False
        self.rect.centerx = GIANT_FROG_SPAWN_X
        self.rect.bottom = min(-30, camera_y - 30)
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, GIANT_FROG_INTRO_DROP_SPEED)
        self._play("jump", restart=True)
        return True

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        if not self.active or self.phase != "active":
            return False
        if attack_id == self.last_hit_attack_id:
            return False
        self.last_hit_attack_id = attack_id
        self.health = max(0, self.health - amount)
        self.hit_animation_remaining = GIANT_FROG_HIT_FLASH_DURATION
        if self.health <= 0:
            self._begin_death()
        return True

    def _begin_death(self) -> None:
        self.phase = "dying"
        self.active = False
        self.defeated = True
        self.velocity.update(0.0, 0.0)
        self.death_remaining = GIANT_FROG_DEATH_DURATION
        self.shockwaves.clear()
        self.shake_remaining = 0.38
        self._spawn_burst(34)
        frames = load_boss_death_frames((240, 240))
        self.death_effect = AnimatedEffect(
            frames,
            pygame.Vector2(self.rect.centerx, self.rect.centery - 16),
            fps=len(frames) / GIANT_FROG_DEATH_DURATION,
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
        self._update_effects(ground_segments, collision_rects, dt)
        if self.phase in {"waiting", "defeated"}:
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

        self.hit_animation_remaining = max(
            0.0, self.hit_animation_remaining - dt
        )
        if self.phase == "intro_drop":
            if self.combat_state == "intro_pause":
                self.intro_pause_remaining -= dt
                if self.intro_pause_remaining <= 0.0:
                    self.phase = "active"
                    self.active = True
                    self.combat_state = "idle"
                    self.jump_cooldown_remaining = 0.4
                    self._play("idle", restart=True)
                return
            landed = self._move_physics(
                collision_rects, [], None, allow_one_way=False, dt=dt
            )
            self._advance_animation(dt, loop=False)
            if landed:
                self._land(high=True)
                self.combat_state = "intro_pause"
                self.intro_pause_remaining = 0.45
            return

        self._update_active(
            player_rect,
            collision_rects,
            one_way_rects,
            ground_segments,
            camera_y,
            dt,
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
            or abs(player_rect.centerx - self.rect.centerx) > 1350
        ):
            self._warp_above_player(player_rect, ground_segments, camera_y)
            return

        if self.combat_state == "charging":
            self.velocity.update(0.0, 0.0)
            if self._advance_animation(dt, loop=False):
                self.combat_state = "attacking"
                self.charge_fired = False
                self._play("attack", restart=True)
            return
        if self.combat_state == "attacking":
            if self.frame_position >= 1.0 and not self.charge_fired:
                self._spawn_waves(self.rect.bottom)
                self.charge_fired = True
                self.shake_remaining = 0.22
            if self._advance_animation(dt, loop=False):
                self.combat_state = "idle"
                self.jump_cooldown_remaining = 0.6
                self._play("idle", restart=True)
            return
        if self.combat_state == "jumping":
            was_high = self.jump_count % GIANT_FROG_HIGH_JUMP_INTERVAL == 0
            landed = self._move_physics(
                collision_rects,
                one_way_rects,
                player_rect,
                allow_one_way=True,
                dt=dt,
            )
            self._advance_animation(dt, loop=False)
            if landed:
                self._land(high=was_high)
                self.combat_state = "idle"
                self.jump_cooldown_remaining = GIANT_FROG_JUMP_COOLDOWN
                self._play("idle", restart=True)
            return

        self.velocity.x = 0.0
        self._advance_animation(dt, loop=True)
        self.jump_cooldown_remaining = max(
            0.0, self.jump_cooldown_remaining - dt
        )
        if self.jump_cooldown_remaining > 0.0:
            return
        if (
            self.action_count > 0
            and self.action_count % GIANT_FROG_CHARGE_INTERVAL == 0
        ):
            self.action_count += 1
            self.combat_state = "charging"
            self._play("charge", restart=True)
        else:
            self.action_count += 1
            self._start_jump(player_rect)

    def _start_jump(self, player_rect: pygame.Rect) -> None:
        self.jump_count += 1
        high = self.jump_count % GIANT_FROG_HIGH_JUMP_INTERVAL == 0
        jump_speed = (
            GIANT_FROG_HIGH_JUMP_SPEED if high else GIANT_FROG_SMALL_JUMP_SPEED
        )
        max_speed = (
            GIANT_FROG_HIGH_LEAP_SPEED_X if high else GIANT_FROG_MAX_LEAP_SPEED_X
        ) * self.speed_multiplier
        dx = player_rect.centerx - self.rect.centerx
        self.facing = 1 if dx >= 0 else -1
        flight_time = 2.0 * jump_speed / GRAVITY
        speed = min(max_speed, max(85.0 * self.speed_multiplier, abs(dx) / flight_time))
        self.velocity.x = 0.0 if abs(dx) < 34 else self.facing * speed
        self.velocity.y = -jump_speed
        self.grounded = False
        self.landed_on_one_way = False
        self.combat_state = "jumping"
        self._play("jump", restart=True)

    def _land(self, high: bool) -> None:
        self.velocity.update(0.0, 0.0)
        self.shake_remaining = 0.34 if high else 0.14
        self._spawn_dust(18 if high else 9)
        if high:
            self.slam_hitbox_remaining = 0.22
            self._spawn_waves(self.rect.bottom)

    def _spawn_waves(self, ground_y: int) -> None:
        wave_speed = GIANT_FROG_WAVE_SPEED * self.speed_multiplier
        self.shockwaves.extend(
            (
                FrogShockwave(self.rect.centerx - 24, ground_y, -1, speed=wave_speed),
                FrogShockwave(self.rect.centerx + 24, ground_y, 1, speed=wave_speed),
            )
        )

    def _spawn_dust(self, count: int) -> None:
        for _ in range(count):
            direction = self.rng.choice((-1, 1))
            self.particles.append(
                FrogParticle(
                    pygame.Vector2(self.rect.centerx, self.rect.bottom - 4),
                    pygame.Vector2(
                        direction * self.rng.uniform(60, 240),
                        self.rng.uniform(-230, -80),
                    ),
                    self.rng.choice(((151, 139, 135), (190, 89, 73))),
                    self.rng.uniform(3.0, 8.0),
                    self.rng.uniform(0.35, 0.7),
                )
            )

    def _spawn_burst(self, count: int) -> None:
        for _ in range(count):
            angle = self.rng.uniform(0.0, math.tau)
            speed = self.rng.uniform(80.0, 310.0)
            self.particles.append(
                FrogParticle(
                    pygame.Vector2(self.rect.center),
                    pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed),
                    self.rng.choice(((231, 52, 73), (255, 184, 82), (224, 222, 211))),
                    self.rng.uniform(4.0, 10.0),
                    self.rng.uniform(0.45, 0.9),
                )
            )

    def _update_effects(
        self,
        ground_segments: list[pygame.Rect],
        collision_rects: list[pygame.Rect],
        dt: float,
    ) -> None:
        self.shake_remaining = max(0.0, self.shake_remaining - dt)
        self.slam_hitbox_remaining = max(0.0, self.slam_hitbox_remaining - dt)
        for wave in self.shockwaves:
            wave.update(ground_segments, collision_rects, dt)
        self.shockwaves = [wave for wave in self.shockwaves if wave.alive]
        for particle in self.particles:
            particle.update(dt)
        self.particles = [particle for particle in self.particles if particle.alive]

    def _play(self, name: str, restart: bool = False) -> None:
        if name != self.animation_name or restart:
            self.animation_name = name
            self.frame_position = 0.0

    def _advance_animation(self, dt: float, loop: bool) -> bool:
        frames = self.animations[self.animation_name]
        self.frame_position += ANIMATION_FPS * dt
        if loop:
            self.frame_position %= len(frames)
            return False
        if self.frame_position >= len(frames):
            self.frame_position = float(len(frames) - 1)
            return True
        return False

    def _warp_above_player(
        self,
        player_rect: pygame.Rect,
        ground_segments: list[pygame.Rect],
        camera_y: int,
    ) -> None:
        half_width = self.rect.width // 2
        target_x = player_rect.centerx
        best_distance = float("inf")
        for segment in ground_segments:
            clamped = max(
                segment.left + half_width,
                min(target_x, segment.right - half_width),
            )
            distance = abs(clamped - target_x)
            if distance < best_distance:
                best_distance = distance
                target_x = clamped
        self.rect.centerx = target_x
        self.rect.bottom = min(camera_y - 40, player_rect.top - 260)
        self.position.update(self.rect.topleft)
        self.velocity.update(0.0, 240.0)
        self.combat_state = "jumping"
        self.grounded = False
        self._play("jump", restart=True)

    def _move_physics(
        self,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        player_rect: pygame.Rect | None,
        *,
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
                top = min(landing_tops)
                if not self.grounded or top < self.rect.bottom:
                    self.rect.bottom = top
                    self.position.y = float(self.rect.y)
                    self.velocity.y = 0.0
                    self.grounded = True
                    self.landed_on_one_way = True
        return self.grounded and vertical_velocity > 0

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        for wave in self.shockwaves:
            wave.draw(surface, camera_x, camera_y)

        if self.visible:
            if self.phase == "dying":
                if self.death_effect is not None:
                    self.death_effect.draw(surface, camera_x, camera_y)
            else:
                animation_name = self.animation_name
                frame_position = self.frame_position
                if self.hit_animation_remaining > 0.0 and self.phase == "active":
                    animation_name = "hit"
                    elapsed = GIANT_FROG_HIT_FLASH_DURATION - self.hit_animation_remaining
                    frame_position = min(
                        len(self.animations["hit"]) - 1,
                        elapsed * ANIMATION_FPS,
                    )
                frames = self.animations[animation_name]
                image = frames[min(len(frames) - 1, int(frame_position))]
                if self.facing < 0:
                    image = pygame.transform.flip(image, True, False)

                if self.combat_state == "charging":
                    image = image.copy()
                    pulse = 70 + round(45 * math.sin(self.frame_position * 2.4))
                    image.fill((pulse, 15, 10, 0), special_flags=pygame.BLEND_RGBA_ADD)

                rect = image.get_rect()
                rect.centerx = self.rect.centerx - camera_x
                visible_bounds = image.get_bounding_rect(min_alpha=4)
                rect.top = (
                    self.rect.bottom
                    - camera_y
                    + 4
                    - visible_bounds.bottom
                )
                if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                    surface.blit(image, rect)

        for particle in self.particles:
            particle.draw(surface, camera_x, camera_y)
