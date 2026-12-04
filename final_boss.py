"""Level 5 Monstrum final-boss encounter."""

from dataclasses import dataclass
import math
from pathlib import Path
import random
import re

import pygame

from effects import AnimatedEffect, load_boss_death_frames
from settings import (
    FINAL_BOSS_BACKGROUND_X,
    FINAL_BOSS_CONTACT_DAMAGE,
    FINAL_BOSS_ARENA_LEFT,
    FINAL_BOSS_DEATH_DURATION,
    FINAL_BOSS_EMERGENCE_DAMAGE,
    FINAL_BOSS_GROUND_Y,
    FINAL_BOSS_HEAD_PHASE_DAMAGE,
    FINAL_BOSS_HEADBUTT_DAMAGE,
    FINAL_BOSS_INTRO_DURATION,
    FINAL_BOSS_MAX_HEALTH,
    FINAL_BOSS_PIERCE_INTERVAL,
    FINAL_BOSS_POOL_WARNING_DURATION,
    FINAL_BOSS_TENTACLE_ATTACK_COOLDOWN,
    FINAL_BOSS_TENTACLE_DAMAGE,
    FINAL_BOSS_TENTACLE_COUNT,
    FINAL_BOSS_TENTACLE_HEALTH,
    FINAL_BOSS_TRIGGER_X,
)


ASSET_ROOT = Path("animations") / "enemy" / "final boss" / "Blasphemous"
ATTACK_SHEET = ASSET_ROOT / "attack" / "final_boss_attack.png"
APPEARANCE_ROOT = ASSET_ROOT / "appearance"
LONG_SMASH_ROOT = ASSET_ROOT / "long ground smash"
ATTACK_COLUMNS = 8
ARENA_MIN_X = FINAL_BOSS_ARENA_LEFT + 60
ARENA_MAX_X = 9280
BACKGROUND_TRANSFER_DURATION = 1.25
LONG_SMASH_ANCHOR_X = 50
LONG_SMASH_REACH = 230
LONG_SMASH_HITBOX_HEIGHT = 68


def _trim(surface: pygame.Surface) -> pygame.Surface:
    bounds = surface.get_bounding_rect(min_alpha=4)
    if bounds.width <= 0 or bounds.height <= 0:
        return pygame.Surface((1, 1), pygame.SRCALPHA)
    return surface.subsurface(bounds).copy()


def _scale_frames(
    frames: list[pygame.Surface], scale: float
) -> list[pygame.Surface]:
    scaled: list[pygame.Surface] = []
    for frame in frames:
        size = (
            max(1, round(frame.get_width() * scale)),
            max(1, round(frame.get_height() * scale)),
        )
        scaled.append(pygame.transform.scale(frame, size))
    return scaled


def _load_attack_rows() -> list[list[pygame.Surface]]:
    sheet = pygame.image.load(ATTACK_SHEET).convert_alpha()
    if sheet.get_width() % ATTACK_COLUMNS or sheet.get_height() < 1792:
        raise ValueError(
            "Final boss attack sheet must be 8 columns and at least 1792px tall"
        )
    cell_width = sheet.get_width() // ATTACK_COLUMNS
    # The generated artwork visually overlaps its nominal rows. Explicit bands
    # prevent tall sprites from the next sequence being captured as airborne
    # blood pools.
    row_bands = (
        (160, 310),
        (310, 720),
        (720, 1100),
        (1460, 1792),
    )
    rows: list[list[pygame.Surface]] = []
    for top, bottom in row_bands:
        frames: list[pygame.Surface] = []
        for column in range(ATTACK_COLUMNS):
            cell = sheet.subsurface(
                pygame.Rect(
                    column * cell_width,
                    top,
                    cell_width,
                    bottom - top,
                )
            ).copy()
            frames.append(_trim(cell))
        rows.append(_scale_frames(frames, 0.68))
    return rows


def _appearance_number(path: Path) -> int:
    match = re.search(r"(\d+)$", path.stem)
    return int(match.group(1)) if match else 0


def _load_head_rows() -> list[list[pygame.Surface]]:
    paths = sorted(APPEARANCE_ROOT.glob("*.png"), key=_appearance_number)
    frames = [_trim(pygame.image.load(path).convert_alpha()) for path in paths]
    if len(frames) != 32:
        raise ValueError(
            f"Expected 32 final boss appearance frames, found {len(frames)}"
        )
    return [frames[index : index + 8] for index in range(0, 32, 8)]


def _long_smash_number(path: Path) -> tuple[int, int]:
    match = re.search(r"_(\d+)(?:\.(\d+))?$", path.stem)
    if match is None:
        return (0, 0)
    return (int(match.group(1)), int(match.group(2) or 0))


def _load_long_smash_frames() -> list[pygame.Surface]:
    paths = sorted(LONG_SMASH_ROOT.glob("*.png"), key=_long_smash_number)
    frames = [_trim(pygame.image.load(path).convert_alpha()) for path in paths]
    if len(frames) != 16:
        raise ValueError(
            f"Expected 16 long ground-smash frames, found {len(frames)}"
        )
    return frames


def _frame(frames: list[pygame.Surface], progress: float) -> pygame.Surface:
    index = min(len(frames) - 1, max(0, int(progress * len(frames))))
    return frames[index]


def _grounded_long_smash_image(
    image: pygame.Surface, facing: int
) -> pygame.Surface:
    if facing >= 0:
        return image
    return pygame.transform.flip(image, True, False)


def _grounded_long_smash_rect(
    image: pygame.Surface,
    x: float,
    facing: int,
    camera_x: int,
    camera_y: int,
) -> pygame.Rect:
    screen_x = round(x - camera_x)
    ground_y = FINAL_BOSS_GROUND_Y - camera_y + 3
    if facing >= 0:
        return image.get_rect(
            bottomleft=(screen_x - LONG_SMASH_ANCHOR_X, ground_y)
        )
    return image.get_rect(
        bottomright=(screen_x + LONG_SMASH_ANCHOR_X, ground_y)
    )


@dataclass
class TentacleStrike:
    """A disposable long-range slam used while Monstrum is exposed."""

    x: float
    warning_frames: list[pygame.Surface]
    slam_frames: list[pygame.Surface]
    facing: int
    phase: str = "warning"
    elapsed: float = 0.0
    just_impacted: bool = False
    impact_reported: bool = False

    @property
    def finished(self) -> bool:
        return self.phase == "finished"

    @property
    def active_hitbox(self) -> pygame.Rect | None:
        if self.phase != "slam":
            return None
        progress = self.elapsed / 1.12
        if 0.66 <= progress <= 0.84:
            left = (
                round(self.x) - 28
                if self.facing >= 0
                else round(self.x) - LONG_SMASH_REACH
            )
            return pygame.Rect(
                left,
                FINAL_BOSS_GROUND_Y - LONG_SMASH_HITBOX_HEIGHT + 4,
                LONG_SMASH_REACH + 28,
                LONG_SMASH_HITBOX_HEIGHT,
            )
        return None

    def update(self, dt: float) -> None:
        self.just_impacted = False
        self.elapsed += dt
        if self.phase == "warning" and self.elapsed >= 0.58:
            self.phase = "slam"
            self.elapsed = 0.0
        elif self.phase == "slam":
            progress = self.elapsed / 1.12
            if progress >= 0.66 and not self.impact_reported:
                self.impact_reported = True
                self.just_impacted = True
            if self.elapsed >= 1.12:
                self.phase = "finished"

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        if self.phase == "finished":
            return
        if self.phase == "warning":
            frames = self.warning_frames
            progress = min(0.999, self.elapsed / 0.58)
            image = _frame(frames, progress)
            rect = image.get_rect(
                midbottom=(
                    round(self.x - camera_x),
                    FINAL_BOSS_GROUND_Y - camera_y + 3,
                )
            )
        else:
            progress = min(0.999, self.elapsed / 1.12)
            image = _grounded_long_smash_image(
                _frame(self.slam_frames, progress), self.facing
            )
            rect = _grounded_long_smash_rect(
                image, self.x, self.facing, camera_x, camera_y
            )
        surface.blit(image, rect)


@dataclass
class GroundPierce:
    """A warned blood spike that rapidly erupts beneath the player."""

    x: float
    warning_frames: list[pygame.Surface]
    pierce_frames: list[pygame.Surface]
    phase: str = "warning"
    elapsed: float = 0.0
    just_pierced: bool = False
    pierce_reported: bool = False

    @property
    def finished(self) -> bool:
        return self.phase == "finished"

    @property
    def active_hitbox(self) -> pygame.Rect | None:
        if self.phase != "pierce":
            return None
        progress = self.elapsed / 0.48
        if 0.20 <= progress <= 0.68:
            return pygame.Rect(
                round(self.x) - 34,
                FINAL_BOSS_GROUND_Y - 184,
                68,
                188,
            )
        return None

    def update(self, dt: float) -> None:
        self.just_pierced = False
        self.elapsed += dt
        if self.phase == "warning" and self.elapsed >= 0.46:
            self.phase = "pierce"
            self.elapsed = 0.0
        elif self.phase == "pierce":
            progress = self.elapsed / 0.48
            if progress >= 0.20 and not self.pierce_reported:
                self.pierce_reported = True
                self.just_pierced = True
            if self.elapsed >= 0.48:
                self.phase = "finished"

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        if self.phase == "finished":
            return
        if self.phase == "warning":
            image = _frame(
                self.warning_frames, min(0.999, self.elapsed / 0.46)
            )
        else:
            image = _frame(
                self.pierce_frames, min(0.999, self.elapsed / 0.48)
            )
        rect = image.get_rect(
            midbottom=(
                round(self.x - camera_x),
                FINAL_BOSS_GROUND_Y - camera_y + 3,
            )
        )
        surface.blit(image, rect)


class AnchoredTentacle:
    """A fixed shield tentacle with independent health and repeated slams."""

    def __init__(
        self,
        x: float,
        warning_frames: list[pygame.Surface],
        emergence_frames: list[pygame.Surface],
        long_slam_frames: list[pygame.Surface],
        impact_frames: list[pygame.Surface],
        *,
        spawn_delay: float,
        attack_cooldown: float,
    ) -> None:
        self.x = x
        self.warning_frames = warning_frames
        self.emergence_frames = emergence_frames
        self.long_slam_frames = long_slam_frames
        self.impact_frames = impact_frames
        # Anchored tentacles do not melt after every strike. Play the generated
        # slam through its long ground hold, then reverse the overhead motion
        # until the tentacle returns to its upright frame.
        self.attack_frames = (
            long_slam_frames[3:13]
            + list(reversed(long_slam_frames[3:11]))
        )
        self.max_health = FINAL_BOSS_TENTACLE_HEALTH
        self.health = self.max_health
        self.last_damage_taken = 0
        self.last_hit_attack_id: int | None = None
        self.rect = pygame.Rect(0, 0, 116, 224)
        self.rect.midbottom = (round(x), FINAL_BOSS_GROUND_Y + 2)
        self.phase = "waiting"
        self.active = False
        self.visible = False
        self.elapsed = 0.0
        self.spawn_delay = spawn_delay
        self.attack_cooldown = attack_cooldown
        self.cooldown_remaining = attack_cooldown
        self.hit_flash_remaining = 0.0
        self.just_impacted = False
        self.impact_reported = False
        self.facing = 1

    @property
    def finished(self) -> bool:
        return self.phase == "destroyed"

    @property
    def active_hitbox(self) -> pygame.Rect | None:
        if self.phase != "attack":
            return None
        progress = self.elapsed / 1.28
        if 0.43 <= progress <= 0.59:
            left = (
                round(self.x) - 28
                if self.facing >= 0
                else round(self.x) - LONG_SMASH_REACH
            )
            return pygame.Rect(
                left,
                FINAL_BOSS_GROUND_Y - LONG_SMASH_HITBOX_HEIGHT + 4,
                LONG_SMASH_REACH + 28,
                LONG_SMASH_HITBOX_HEIGHT,
            )
        return None

    def take_damage(
        self, amount: int, attack_id: int, strike_direction: int
    ) -> bool:
        del strike_direction
        if not self.active or self.phase not in {"idle", "attack"}:
            return False
        if attack_id == self.last_hit_attack_id:
            return False
        self.last_hit_attack_id = attack_id
        self.last_damage_taken = min(amount, self.health)
        self.health = max(0, self.health - self.last_damage_taken)
        self.hit_flash_remaining = 0.16
        if self.health <= 0:
            self.active = False
            self.phase = "dying"
            self.elapsed = 0.0
        return True

    def update(self, dt: float, player_x: int) -> None:
        self.just_impacted = False
        self.hit_flash_remaining = max(0.0, self.hit_flash_remaining - dt)
        if self.phase == "destroyed":
            return
        if self.phase == "waiting":
            self.spawn_delay -= dt
            if self.spawn_delay <= 0.0:
                self.phase = "warning"
                self.visible = True
                self.elapsed = 0.0
            return

        self.elapsed += dt
        if self.phase == "warning":
            if self.elapsed >= 0.72:
                self.phase = "emerge"
                self.elapsed = 0.0
        elif self.phase == "emerge":
            if self.elapsed >= 0.72:
                self.phase = "idle"
                self.elapsed = 0.0
                self.active = True
                self.cooldown_remaining = self.attack_cooldown
        elif self.phase == "idle":
            self.cooldown_remaining -= dt
            if self.cooldown_remaining <= 0.0:
                self.phase = "attack"
                self.elapsed = 0.0
                self.impact_reported = False
                self.facing = 1 if player_x >= self.x else -1
        elif self.phase == "attack":
            progress = self.elapsed / 1.28
            if progress >= 0.43 and not self.impact_reported:
                self.impact_reported = True
                self.just_impacted = True
            if self.elapsed >= 1.28:
                self.phase = "idle"
                self.elapsed = 0.0
                self.cooldown_remaining = self.attack_cooldown
        elif self.phase == "dying" and self.elapsed >= 0.58:
            self.phase = "destroyed"
            self.visible = False

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int) -> None:
        if not self.visible or self.phase == "destroyed":
            return
        if self.phase == "warning":
            image = _frame(
                self.warning_frames, min(0.999, self.elapsed / 0.72)
            )
        elif self.phase == "emerge":
            image = _frame(
                self.emergence_frames, min(0.999, self.elapsed / 0.72)
            )
        elif self.phase == "attack":
            image = _frame(
                self.attack_frames, min(0.999, self.elapsed / 1.28)
            )
            image = _grounded_long_smash_image(image, self.facing)
        elif self.phase == "dying":
            image = _frame(
                self.impact_frames, min(0.999, self.elapsed / 0.58)
            )
        else:
            image = self.emergence_frames[-1]

        if self.hit_flash_remaining > 0.0:
            image = image.copy()
            image.fill(
                (95, 35, 35, 0),
                special_flags=pygame.BLEND_RGBA_ADD,
            )
        if self.phase == "attack":
            rect = _grounded_long_smash_rect(
                image, self.x, self.facing, camera_x, camera_y
            )
        else:
            rect = image.get_rect(
                midbottom=(
                    round(self.x - camera_x),
                    FINAL_BOSS_GROUND_Y - camera_y + 3,
                )
            )
        surface.blit(image, rect)
        if self.active and self.health > 0:
            self._draw_health_bar(
                surface,
                round(self.x - camera_x),
                FINAL_BOSS_GROUND_Y - camera_y - self.rect.height - 10,
            )

    def _draw_health_bar(
        self, surface: pygame.Surface, center_x: int, y: int
    ) -> None:
        width, height = 74, 7
        x = center_x - width // 2
        pygame.draw.rect(
            surface,
            (24, 13, 17),
            (x - 2, y - 2, width + 4, height + 4),
        )
        pygame.draw.rect(surface, (66, 22, 30), (x, y, width, height))
        health_width = round(width * self.health / self.max_health)
        pygame.draw.rect(surface, (211, 39, 55), (x, y, health_width, height))


class FinalBoss:
    """Background horror that attacks through blood tentacles and a vulnerable head."""

    _cached_assets: tuple[
        list[list[pygame.Surface]],
        list[list[pygame.Surface]],
        list[pygame.Surface],
    ] | None = None

    mob_key = "final_boss"
    name = "Monstrum"
    hud_color = (204, 27, 45)
    exit_prompt = "Defeat Monstrum to unlock the catacomb exit!"

    def __init__(self) -> None:
        if FinalBoss._cached_assets is None:
            FinalBoss._cached_assets = (
                _load_attack_rows(),
                _load_head_rows(),
                _load_long_smash_frames(),
            )
        self.attack_rows, raw_head_rows, self.long_slam_frames = (
            FinalBoss._cached_assets
        )

        self.head_rows = [_scale_frames(row, 0.86) for row in raw_head_rows]
        self.background_rows = [
            _scale_frames(row, 1.72) for row in raw_head_rows
        ]
        self.warning_frames = self.attack_rows[0]
        self.emergence_frames = self.attack_rows[1]
        self.impact_frames = self.attack_rows[3]
        self.pierce_frames = self.attack_rows[3]

        self.max_health = FINAL_BOSS_MAX_HEALTH
        self.health = self.max_health
        self.damage_multiplier = 1.0
        self.speed_multiplier = 1.0
        self.rect = pygame.Rect(0, 0, 158, 146)
        self.phase = "waiting"
        self.active = False
        self.visible = False
        self.defeated = False
        self.background_visible = False
        self.phase_elapsed = 0.0
        self.animation_elapsed = 0.0
        self.shake_remaining = 0.0
        self.last_hit_attack_id: int | None = None
        self.last_damage_taken = 0

        self.anchored_tentacles: list[AnchoredTentacle] = []
        self.tentacles: list[TentacleStrike] = []
        self.pierces: list[GroundPierce] = []
        self.tentacle_spawn_timer = 0.0
        self.pierce_spawn_timer = FINAL_BOSS_PIERCE_INTERVAL
        self.wave_index = 0
        self.head_phase_damage = 0
        self.head_target_x = float(FINAL_BOSS_BACKGROUND_X)
        self.head_x = self.head_target_x
        self.headbutt_start_x = self.head_x
        self.headbutt_direction = 1
        self.headbutt_elapsed = 0.0
        self.headbutt_cooldown = 0.0
        self.hit_reaction_remaining = 0.0
        self.rng = random.Random(5505)
        self._pending_sfx: list[tuple[str, str]] = []
        self.death_effect: AnimatedEffect | None = None

    def apply_dev_stats(self, stats: object) -> None:
        self.max_health = max(1, int(stats.health))
        self.health = self.max_health
        self.damage_multiplier = max(0.05, float(stats.attack_multiplier))
        self.speed_multiplier = max(0.05, float(stats.speed_multiplier))

    def _scaled_damage(self, base: int) -> int:
        return max(1, round(base * self.damage_multiplier))

    def consume_sfx_events(self) -> list[tuple[str, str]]:
        events = list(self._pending_sfx)
        self._pending_sfx.clear()
        return events

    @property
    def is_intro_active(self) -> bool:
        return self.phase == "intro"

    @property
    def is_fight_active(self) -> bool:
        return self.phase not in {"waiting", "defeated"}

    @property
    def is_hud_visible(self) -> bool:
        return self.phase not in {"waiting", "intro", "defeated"}

    @property
    def damage_targets(self) -> tuple[AnchoredTentacle, ...]:
        return tuple(self.anchored_tentacles)

    @property
    def camera_shake_offset(self) -> tuple[int, int]:
        if self.phase == "intro":
            fade = min(1.0, self.phase_elapsed / 0.55)
            strength = 5.0 + 5.0 * fade
            pulse = self.phase_elapsed * 56.0
            return (
                round(math.sin(pulse) * strength),
                round(math.cos(pulse * 1.27) * strength * 0.62),
            )
        if self.shake_remaining <= 0.0:
            return (0, 0)
        strength = min(1.0, self.shake_remaining / 0.34)
        pulse = self.shake_remaining * 95.0
        return (
            round(math.sin(pulse) * 8 * strength),
            round(math.cos(pulse * 1.31) * 5 * strength),
        )

    @property
    def active_attacks(self) -> tuple[tuple[pygame.Rect, int], ...]:
        attacks: list[tuple[pygame.Rect, int]] = []
        tentacle_damage = self._scaled_damage(FINAL_BOSS_TENTACLE_DAMAGE)
        for tentacle in self.anchored_tentacles:
            hitbox = tentacle.active_hitbox
            if hitbox is not None:
                attacks.append((hitbox, tentacle_damage))
        for tentacle in self.tentacles:
            hitbox = tentacle.active_hitbox
            if hitbox is not None:
                attacks.append((hitbox, tentacle_damage))
        for pierce in self.pierces:
            hitbox = pierce.active_hitbox
            if hitbox is not None:
                attacks.append((hitbox, tentacle_damage))

        if self.phase == "head_emerge":
            progress = self.phase_elapsed / 0.86
            if 0.5 <= progress <= 0.82:
                attacks.append(
                    (
                        self.rect.inflate(34, 12),
                        self._scaled_damage(FINAL_BOSS_EMERGENCE_DAMAGE),
                    )
                )
        if (
            self.phase == "head_active"
            and 0.20 <= self.headbutt_elapsed <= 0.56
        ):
            attacks.append(
                (
                    self.rect.inflate(50, 12),
                    self._scaled_damage(FINAL_BOSS_HEADBUTT_DAMAGE),
                )
            )
        if self.phase == "head_active":
            attacks.append(
                (
                    self.rect.inflate(12, 4),
                    self._scaled_damage(FINAL_BOSS_CONTACT_DAMAGE),
                )
            )
        return tuple(attacks)

    def check_trigger(self, player_rect: pygame.Rect, camera_y: int) -> bool:
        del camera_y
        if self.phase != "waiting" or player_rect.centerx < FINAL_BOSS_TRIGGER_X:
            return False
        self.phase = "intro"
        self.phase_elapsed = 0.0
        self.animation_elapsed = 0.0
        self.background_visible = True
        self.active = False
        self.visible = False
        return True

    def take_damage(
        self, amount: int, attack_id: int, strike_direction: int
    ) -> bool:
        del strike_direction
        if not self.active or self.phase != "head_active":
            return False
        if attack_id == self.last_hit_attack_id:
            return False
        self.last_hit_attack_id = attack_id
        phase_remaining = FINAL_BOSS_HEAD_PHASE_DAMAGE - self.head_phase_damage
        self.last_damage_taken = min(amount, self.health, phase_remaining)
        self.health = max(0, self.health - self.last_damage_taken)
        self.head_phase_damage += self.last_damage_taken
        self.hit_reaction_remaining = 0.30
        if self.health <= 0:
            self._begin_death()
        elif self.head_phase_damage >= FINAL_BOSS_HEAD_PHASE_DAMAGE:
            self._begin_head_retreat()
        return True

    def update(
        self,
        player_rect: pygame.Rect,
        collision_rects: list[pygame.Rect],
        one_way_rects: list[pygame.Rect],
        ground_segments: list[pygame.Rect],
        camera_y: int,
        dt: float,
    ) -> None:
        del collision_rects, one_way_rects, ground_segments, camera_y
        if self.phase in {"waiting", "defeated"}:
            return

        action_dt = (
            dt * self.speed_multiplier
            if self.phase
            in {
                "tentacles",
                "head_warning",
                "head_emerge",
                "head_active",
                "head_retreat",
                "background_return",
            }
            else dt
        )
        self.phase_elapsed += action_dt
        self.animation_elapsed += action_dt
        self.shake_remaining = max(0.0, self.shake_remaining - dt)
        self.hit_reaction_remaining = max(
            0.0, self.hit_reaction_remaining - dt
        )
        self._update_anchored_tentacles(action_dt, player_rect.centerx)
        self._update_tentacles(action_dt)
        self._update_pierces(action_dt)

        if self.phase == "intro":
            if self.phase_elapsed >= FINAL_BOSS_INTRO_DURATION:
                self._begin_tentacle_phase()
            return

        if self.phase == "tentacles":
            if (
                self.anchored_tentacles
                and all(tentacle.finished for tentacle in self.anchored_tentacles)
            ):
                self._begin_head_warning(player_rect.centerx)
            else:
                self._update_pierce_spawning(player_rect.centerx, action_dt)
            return

        if self.phase == "head_warning":
            if self.phase_elapsed >= BACKGROUND_TRANSFER_DURATION:
                self.phase = "head_emerge"
                self.phase_elapsed = 0.0
                self.background_visible = False
                self.visible = True
                self._update_head_rect(self.head_target_x)
            return

        if self.phase == "head_emerge":
            self._update_head_rect(self.head_target_x)
            if self.phase_elapsed >= 0.86:
                self.phase = "head_active"
                self.phase_elapsed = 0.0
                self.animation_elapsed = 0.0
                self.active = True
                self.head_phase_damage = 0
                self.headbutt_cooldown = 0.72
                self.tentacle_spawn_timer = (
                    FINAL_BOSS_TENTACLE_ATTACK_COOLDOWN
                )
                self.pierce_spawn_timer = FINAL_BOSS_PIERCE_INTERVAL
            return

        if self.phase == "head_active":
            self._update_head_active(player_rect, action_dt)
            self.tentacle_spawn_timer -= action_dt
            max_tentacles = 2 if self.wave_index >= 3 else 1
            if (
                self.tentacle_spawn_timer <= 0.0
                and len(self.tentacles) + len(self.pierces) < max_tentacles
            ):
                self._spawn_tentacle(player_rect.centerx)
                self.tentacle_spawn_timer = (
                    FINAL_BOSS_TENTACLE_ATTACK_COOLDOWN
                )
            self._update_pierce_spawning(player_rect.centerx, action_dt)
            return

        if self.phase == "head_retreat":
            self._update_head_rect(self.head_target_x)
            if self.phase_elapsed >= 0.86:
                self.visible = False
                self.phase = "background_return"
                self.phase_elapsed = 0.0
                self.animation_elapsed = 0.0
                self.background_visible = True
            return

        if self.phase == "background_return":
            if self.phase_elapsed >= BACKGROUND_TRANSFER_DURATION:
                self._begin_tentacle_phase()
            return

        if self.phase == "dying":
            self._update_head_rect(self.head_x)
            if self.death_effect is not None:
                self.death_effect.update(dt)
            if self.phase_elapsed >= FINAL_BOSS_DEATH_DURATION:
                self.phase = "defeated"
                self.defeated = True
                self.visible = False
                self.background_visible = False
                self.death_effect = None

    def _update_tentacles(self, dt: float) -> None:
        for tentacle in self.tentacles:
            tentacle.update(dt)
            if tentacle.just_impacted:
                self.shake_remaining = max(self.shake_remaining, 0.30)
                self._pending_sfx.append(("play", "tentacle_splash"))
        self.tentacles = [
            tentacle for tentacle in self.tentacles if not tentacle.finished
        ]

    def _update_pierces(self, dt: float) -> None:
        for pierce in self.pierces:
            pierce.update(dt)
            if pierce.just_pierced:
                self.shake_remaining = max(self.shake_remaining, 0.18)
                self._pending_sfx.append(("play", "tentacle_pierce"))
        self.pierces = [
            pierce for pierce in self.pierces if not pierce.finished
        ]

    def _update_pierce_spawning(self, player_x: int, dt: float) -> None:
        self.pierce_spawn_timer -= dt
        if self.pierce_spawn_timer <= 0.0 and not self.pierces:
            self._spawn_pierce(player_x)
            self.pierce_spawn_timer = FINAL_BOSS_PIERCE_INTERVAL

    def _update_anchored_tentacles(
        self, dt: float, player_x: int
    ) -> None:
        for tentacle in self.anchored_tentacles:
            was_attacking = tentacle.phase == "attack"
            tentacle.update(dt, player_x)
            if tentacle.just_impacted:
                self._pending_sfx.append(("play", "tentacle_splash"))
            if was_attacking and tentacle.phase == "idle":
                self.shake_remaining = max(self.shake_remaining, 0.22)

    def _begin_tentacle_phase(self) -> None:
        self.phase = "tentacles"
        self.phase_elapsed = 0.0
        self.animation_elapsed = 0.0
        self.active = False
        self.visible = False
        self.background_visible = True
        self.tentacles.clear()
        self.pierces.clear()
        self.wave_index += 1
        self.pierce_spawn_timer = FINAL_BOSS_PIERCE_INTERVAL
        usable_width = ARENA_MAX_X - ARENA_MIN_X - 160
        spacing = usable_width / max(1, FINAL_BOSS_TENTACLE_COUNT - 1)
        self.anchored_tentacles = [
            AnchoredTentacle(
                ARENA_MIN_X + 80 + spacing * index,
                self.warning_frames,
                self.emergence_frames,
                self.long_slam_frames,
                self.impact_frames,
                spawn_delay=index * 0.14,
                attack_cooldown=FINAL_BOSS_TENTACLE_ATTACK_COOLDOWN,
            )
            for index in range(FINAL_BOSS_TENTACLE_COUNT)
        ]
        self.tentacle_spawn_timer = 0.0

    def _begin_head_warning(self, player_x: int) -> None:
        self.phase = "head_warning"
        self.phase_elapsed = 0.0
        self.head_target_x = float(
            max(ARENA_MIN_X, min(player_x, ARENA_MAX_X))
        )
        self.head_x = self.head_target_x
        self.anchored_tentacles.clear()
        self.pierces.clear()

    def _begin_head_retreat(self) -> None:
        self.phase = "head_retreat"
        self.phase_elapsed = 0.0
        self.active = False
        self.tentacles.clear()
        self.pierces.clear()

    def _spawn_tentacle(self, player_x: int) -> None:
        facing = self.rng.choice((-1, 1))
        target_offset = self.rng.choice((-24, 0, 24))
        x = player_x + target_offset - facing * 124
        if facing >= 0:
            x = max(ARENA_MIN_X, min(x, ARENA_MAX_X - LONG_SMASH_REACH))
        else:
            x = max(ARENA_MIN_X + LONG_SMASH_REACH, min(x, ARENA_MAX_X))
        self.tentacles.append(
            TentacleStrike(
                float(x),
                self.warning_frames,
                self.long_slam_frames,
                facing,
            )
        )

    def _spawn_pierce(self, player_x: int) -> None:
        x = max(ARENA_MIN_X, min(player_x, ARENA_MAX_X))
        self.pierces.append(
            GroundPierce(
                float(x),
                self.warning_frames,
                self.pierce_frames,
            )
        )

    def _update_head_active(
        self, player_rect: pygame.Rect, dt: float
    ) -> None:
        if self.headbutt_elapsed > 0.0:
            self.headbutt_elapsed += dt
            progress = min(1.0, self.headbutt_elapsed / 0.72)
            distance = (
                math.sin(math.pi * progress) * 100 * self.headbutt_direction
            )
            self.head_x = self.headbutt_start_x + distance
            if progress >= 1.0:
                self.headbutt_elapsed = 0.0
                self.head_x = self.headbutt_start_x
                self.headbutt_cooldown = 1.10
        else:
            self.headbutt_cooldown -= dt
            if self.headbutt_cooldown <= 0.0:
                self.headbutt_start_x = self.head_target_x
                self.headbutt_direction = (
                    1 if player_rect.centerx >= self.head_x else -1
                )
                self.headbutt_elapsed = 0.001
        self._update_head_rect(self.head_x)

    def _update_head_rect(self, center_x: float) -> None:
        self.rect.size = (158, 146)
        self.rect.midbottom = (round(center_x), FINAL_BOSS_GROUND_Y + 2)

    def _begin_death(self) -> None:
        self.phase = "dying"
        self.phase_elapsed = 0.0
        self.animation_elapsed = 0.0
        self.active = False
        self.visible = True
        self.background_visible = False
        self.anchored_tentacles.clear()
        self.tentacles.clear()
        self.pierces.clear()
        self.shake_remaining = 0.85
        frames = load_boss_death_frames((288, 288))
        self.death_effect = AnimatedEffect(
            frames,
            pygame.Vector2(self.head_x, FINAL_BOSS_GROUND_Y - 82),
            fps=10.0,
        )

    def _head_image(self) -> pygame.Surface:
        if self.phase == "head_emerge":
            progress = min(0.999, self.phase_elapsed / 0.86)
            return _frame(list(reversed(self.head_rows[2])), progress)
        if self.phase == "head_retreat":
            progress = min(0.999, self.phase_elapsed / 0.86)
            return _frame(self.head_rows[2], progress)
        if self.phase == "dying":
            progress = min(
                0.999, self.phase_elapsed / FINAL_BOSS_DEATH_DURATION
            )
            return _frame(self.head_rows[3], progress)
        if self.headbutt_elapsed > 0.0 or self.hit_reaction_remaining > 0.0:
            progress = (
                min(0.999, self.headbutt_elapsed / 0.72)
                if self.headbutt_elapsed > 0.0
                else 1.0 - self.hit_reaction_remaining / 0.30
            )
            return _frame(self.head_rows[1], progress)
        index = int(self.animation_elapsed * 7.5) % len(self.head_rows[0])
        return self.head_rows[0][index]

    def draw_background(
        self,
        surface: pygame.Surface,
        camera_x: int = 0,
        camera_y: int = 0,
    ) -> None:
        if not self.background_visible:
            return
        if self.phase == "intro":
            progress = min(
                0.999, self.phase_elapsed / FINAL_BOSS_INTRO_DURATION
            )
            image = _frame(
                list(reversed(self.background_rows[2])), progress
            )
        elif self.phase == "head_warning":
            progress = min(
                0.999, self.phase_elapsed / BACKGROUND_TRANSFER_DURATION
            )
            image = _frame(self.background_rows[2], progress)
        elif self.phase == "background_return":
            progress = min(
                0.999, self.phase_elapsed / BACKGROUND_TRANSFER_DURATION
            )
            image = _frame(
                list(reversed(self.background_rows[2])), progress
            )
        else:
            index = int(self.animation_elapsed * 5.5) % len(
                self.background_rows[0]
            )
            image = self.background_rows[0][index]
        rect = image.get_rect(
            midbottom=(
                FINAL_BOSS_BACKGROUND_X - camera_x,
                FINAL_BOSS_GROUND_Y - camera_y + 34,
            )
        )
        surface.blit(image, rect)

    def draw(
        self,
        surface: pygame.Surface,
        camera_x: int = 0,
        camera_y: int = 0,
    ) -> None:
        for tentacle in self.anchored_tentacles:
            tentacle.draw(surface, camera_x, camera_y)
        for tentacle in self.tentacles:
            tentacle.draw(surface, camera_x, camera_y)
        for pierce in self.pierces:
            pierce.draw(surface, camera_x, camera_y)

        if self.phase == "head_warning":
            progress = min(
                0.999,
                self.phase_elapsed / FINAL_BOSS_POOL_WARNING_DURATION,
            )
            image = _frame(self.warning_frames, progress)
            rect = image.get_rect(
                midbottom=(
                    round(self.head_target_x - camera_x),
                    FINAL_BOSS_GROUND_Y - camera_y + 3,
                )
            )
            surface.blit(image, rect)

        if not self.visible:
            return
        image = self._head_image()
        if self.hit_reaction_remaining > 0.0:
            image = image.copy()
            image.fill(
                (85, 22, 22, 0),
                special_flags=pygame.BLEND_RGBA_ADD,
            )
        rect = image.get_rect(
            midbottom=(
                round(self.head_x - camera_x),
                FINAL_BOSS_GROUND_Y - camera_y + 3,
            )
        )
        surface.blit(image, rect)
        if self.phase == "dying" and self.death_effect is not None:
            self.death_effect.draw(surface, camera_x, camera_y)
