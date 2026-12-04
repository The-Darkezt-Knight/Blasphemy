"""Level 5 crimson catacombs geometry, checkpoints, and rendering (no walls/enemies yet)."""

from dataclasses import dataclass
import math
from pathlib import Path

import pygame

from settings import (
    FINAL_BOSS_ARENA_LEFT,
    FINAL_BOSS_GROUND_Y,
    PLAYER_HEIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


LEVEL_FIVE_WIDTH = 9400
CATACOMB_FLOOR_Y = 670
CHECKPOINT_VISIBLE_HEIGHT = PLAYER_HEIGHT + 6
CHECKPOINT_GLOW_DURATION = 0.65

GROUND_TILE_WIDTH = 96
GROUND_CAP_HEIGHT = 36
GROUND_SUB_HEIGHT = 96
PLATFORM_CLEARANCE = 18

ASSET_ROOT = Path("animations") / "new assets" / "level 5 assets"

# (asset_number, target_width, target_height)
PLATFORM_STYLES: dict[int, tuple[int, int, int]] = {
    144: (28, 58, 38),
    192: (29, 72, 38),
    240: (30, 96, 36),
    288: (33, 104, 44),
    336: (32, 168, 44),
}


@dataclass(frozen=True)
class PlatformSpec:
    x: int
    y: int
    width: int


@dataclass(frozen=True)
class DecorationSpec:
    asset: str
    x: int
    floor_y: int = CATACOMB_FLOOR_Y
    foreground: bool = False
    flip: bool = False


GROUND_LAYOUT = (
    (0, 670, 1060),
    (1240, 630, 880),
    (2300, 570, 820),
    (3300, 660, 960),
    (4440, 580, 720),
    (5340, 670, 980),
    (6500, 610, 810),
    # Wide, level final arena spanning the former last two segments.
    (7490, 600, 1910),
)

PLATFORM_LAYOUT = (
    PlatformSpec(390, 515, 240),
    PlatformSpec(700, 395, 192),
    PlatformSpec(1070, 495, 144),
    PlatformSpec(1450, 450, 288),
    PlatformSpec(1890, 355, 192),
    PlatformSpec(2130, 490, 144),
    PlatformSpec(2550, 415, 240),
    PlatformSpec(2890, 315, 192),
    PlatformSpec(3140, 500, 144),
    PlatformSpec(3550, 435, 336),
    PlatformSpec(4020, 335, 192),
    PlatformSpec(4280, 495, 144),
    PlatformSpec(4630, 390, 288),
    PlatformSpec(5150, 490, 144),
    PlatformSpec(5560, 440, 240),
    PlatformSpec(5940, 335, 192),
    PlatformSpec(6330, 495, 144),
    PlatformSpec(6720, 410, 336),
    PlatformSpec(7190, 320, 192),
    PlatformSpec(7330, 500, 144),
    PlatformSpec(7740, 430, 240),
    PlatformSpec(8160, 335, 192),
    PlatformSpec(8340, 490, 144),
    PlatformSpec(8710, 405, 288),
)

DECORATION_LAYOUT = (
    DecorationSpec("pillar", 295),
    DecorationSpec("parapet", 650),
    DecorationSpec("gateway", 968),
    DecorationSpec("pillar", 1360, 630),
    DecorationSpec("broken_step", 1810, 630),
    DecorationSpec("pier", 2040, 630),
    DecorationSpec("pillar", 2820, 570),
    DecorationSpec("rubble", 3060, 570),
    DecorationSpec("gateway", 3420, 660),
    DecorationSpec("pier", 3920, 660),
    DecorationSpec("pillar", 4220, 660),
    DecorationSpec("pillar", 4550, 580),
    DecorationSpec("parapet", 5060, 580, flip=True),
    DecorationSpec("gateway", 5440),
    DecorationSpec("pillar", 5850),
    DecorationSpec("rubble", 6220),
    DecorationSpec("pier", 6610, 610),
    DecorationSpec("pillar", 7110, 610),
    DecorationSpec("pillar", 7640, 600),
    DecorationSpec("broken_step", 8080, 600, flip=True),
    DecorationSpec("gateway", 8605, 600),
    DecorationSpec("pillar", 9025, 600),
)


def _asset_path(number: int) -> Path:
    return ASSET_ROOT / f"level_5_assets-Photoroom_{number:02d}.png"


def _load_trimmed(number: int, inset: int = 3) -> pygame.Surface:
    raw = pygame.image.load(_asset_path(number)).convert_alpha()
    width = max(1, raw.get_width() - inset * 2)
    height = max(1, raw.get_height() - inset * 2)
    return raw.subsurface(pygame.Rect(inset, inset, width, height)).copy()


def _ground_cap_tile(number: int, size: tuple[int, int]) -> pygame.Surface:
    cropped = _load_trimmed(number, inset=3)
    # Trim the solid-black lower fade out of row-3 ground caps so sub-bricks join cleanly.
    cap_source = cropped.subsurface(
        pygame.Rect(0, 0, cropped.get_width(), min(94, cropped.get_height()))
    )
    solid = pygame.Surface(cap_source.get_size())
    solid.fill((10, 6, 8))
    solid.blit(cap_source, (0, 0))
    return pygame.transform.smoothscale(solid, size).convert()


def _solid_tile(number: int, size: tuple[int, int]) -> pygame.Surface:
    cropped = _load_trimmed(number, inset=3)
    solid = pygame.Surface(cropped.get_size())
    solid.fill((10, 6, 8))
    solid.blit(cropped, (0, 0))
    return pygame.transform.smoothscale(solid, size).convert()


def _build_pillar() -> pygame.Surface:
    """Assemble a realistic 40x176 dark stone column from jamb & pier assets."""
    jamb = _load_trimmed(6, inset=2)
    shaft_slice = jamb.subsurface(pygame.Rect(44, 70, 50, 120)).copy()
    cap_src = _load_trimmed(23, inset=2)
    cap = cap_src.subsurface(pygame.Rect(18, 0, 168, 44)).copy()

    canvas = pygame.Surface((92, 340), pygame.SRCALPHA)
    canvas.blit(shaft_slice, (21, 36))
    canvas.blit(shaft_slice, (21, 146))
    canvas.blit(shaft_slice, (21, 220))
    canvas.blit(pygame.transform.smoothscale(cap, (88, 40)), (2, 0))
    canvas.blit(pygame.transform.smoothscale(cap, (92, 34)), (0, 306))
    return pygame.transform.smoothscale(canvas, (40, 176))


def _build_gateway() -> pygame.Surface:
    """Assemble an open 112x150 catacomb stone portal archway."""
    left_post = _load_trimmed(6, inset=2)
    right_post = _load_trimmed(7, inset=2)
    left_jamb = left_post.subsurface(
        pygame.Rect(24, 0, left_post.get_width() - 24, left_post.get_height())
    )
    right_jamb = right_post.subsurface(
        pygame.Rect(0, 0, right_post.get_width() - 24, right_post.get_height())
    )
    lintel = _load_trimmed(11, inset=2)

    width = left_jamb.get_width() + right_jamb.get_width()
    height = left_jamb.get_height() + 18
    canvas = pygame.Surface((width, height), pygame.SRCALPHA)
    canvas.blit(left_jamb, (0, 18))
    canvas.blit(right_jamb, (left_jamb.get_width(), 18))
    canvas.blit(pygame.transform.smoothscale(lintel, (width, 28)), (0, 0))
    return pygame.transform.smoothscale(canvas, (112, 150))


def _build_pier() -> pygame.Surface:
    """Assemble a compact 46x84 corbelled stone support pier."""
    head = _load_trimmed(22, inset=2)
    body = _load_trimmed(23, inset=2).subsurface(pygame.Rect(34, 30, 140, 68))
    canvas = pygame.Surface((112, 200), pygame.SRCALPHA)
    canvas.blit(pygame.transform.smoothscale(body, (68, 120)), (22, 80))
    canvas.blit(pygame.transform.smoothscale(head, (112, 92)), (0, 0))
    return pygame.transform.smoothscale(canvas, (46, 84))


def _build_checkpoint_totem() -> pygame.Surface:
    """Build a compact 36x78 catacomb stone shrine marker from Level 5 assets."""
    pedestal = _load_trimmed(35, inset=2)
    base = _load_trimmed(23, inset=2).subsurface(pygame.Rect(34, 0, 136, 56))
    canvas = pygame.Surface((82, 148), pygame.SRCALPHA)
    canvas.blit(pygame.transform.smoothscale(base, (76, 48)), (3, 100))
    canvas.blit(pygame.transform.smoothscale(pedestal, (64, 96)), (9, 6))
    return pygame.transform.smoothscale(
        canvas, (36, CHECKPOINT_VISIBLE_HEIGHT)
    )


def _make_floating_platform(
    spec: PlatformSpec, ground_segments: list[pygame.Rect]
) -> tuple[pygame.Rect, int]:
    """Size each catacomb platform realistically and clear of floor geometry."""
    asset_id, width, art_height = PLATFORM_STYLES.get(
        spec.width, (29, spec.width, 68)
    )
    left = spec.x + (spec.width - width) // 2
    y = spec.y
    overlapping_ground = [
        ground.top
        for ground in ground_segments
        if left < ground.right and left + width > ground.left
    ]
    if overlapping_ground:
        highest_ground = min(overlapping_ground)
        y = min(y, highest_ground - art_height - PLATFORM_CLEARANCE)
    return pygame.Rect(left, y, width, 24), asset_id


class LevelFive:
    """Blood-flooded catacombs traversal with realistic platforms, ground, and pillars."""

    hazard_damage = 0

    def __init__(self) -> None:
        self.world_width = LEVEL_FIVE_WIDTH
        self.ground_segments = [
            pygame.Rect(x, y, width, 340) for x, y, width in GROUND_LAYOUT
        ]
        self.floating_platforms: list[pygame.Rect] = []
        self.platform_variants: list[int] = []
        for spec in PLATFORM_LAYOUT:
            rect, variant = _make_floating_platform(spec, self.ground_segments)
            self.floating_platforms.append(rect)
            self.platform_variants.append(variant)

        # Vary silhouettes across similarly sized platform tiers.
        for index, rect in enumerate(self.floating_platforms):
            if rect.width == 58 and index % 2 == 1:
                self.platform_variants[index] = 36
            elif rect.width == 72 and index % 2 == 1:
                self.platform_variants[index] = 31
            elif rect.width == 104 and index % 2 == 1:
                self.platform_variants[index] = 34

        self.hazard_rects: list[pygame.Rect] = []
        self.boundaries = [
            pygame.Rect(-40, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(LEVEL_FIVE_WIDTH, 0, 40, SCREEN_HEIGHT),
            pygame.Rect(0, -40, LEVEL_FIVE_WIDTH, 40),
        ]
        self.boss_arena_locked = False
        self.boss_barrier = pygame.Rect(
            FINAL_BOSS_ARENA_LEFT - 18,
            -40,
            36,
            FINAL_BOSS_GROUND_Y + 40,
        )

        self.spawn_point = pygame.Vector2(120, CATACOMB_FLOOR_Y - 72)
        self.checkpoints = [
            self.spawn_point.copy(),
            pygame.Vector2(2460, 570 - 72),
            pygame.Vector2(6660, 610 - 72),
        ]
        self.active_checkpoint = 0
        self.checkpoint_glow_index: int | None = None
        self.checkpoint_glow_remaining = 0.0

        self.ground_cap_tiles = [
            _ground_cap_tile(num, (GROUND_TILE_WIDTH, GROUND_CAP_HEIGHT))
            for num in (19, 20, 21)
        ]
        self.ground_sub_tiles = [
            _solid_tile(num, (GROUND_TILE_WIDTH, GROUND_SUB_HEIGHT))
            for num in (1, 2)
        ]

        self.platform_sprites: dict[int, pygame.Surface] = {
            28: pygame.transform.smoothscale(_load_trimmed(28), (58, 38)),
            36: pygame.transform.smoothscale(_load_trimmed(36), (58, 34)),
            29: pygame.transform.smoothscale(_load_trimmed(29), (72, 38)),
            31: pygame.transform.smoothscale(_load_trimmed(31), (72, 38)),
            30: pygame.transform.smoothscale(_load_trimmed(30), (96, 36)),
            33: pygame.transform.smoothscale(_load_trimmed(33), (104, 44)),
            34: pygame.transform.smoothscale(_load_trimmed(34), (104, 44)),
            32: pygame.transform.smoothscale(_load_trimmed(32), (168, 44)),
        }

        gateway = _build_gateway()
        self.decorations: dict[str, pygame.Surface] = {
            "pillar": _build_pillar(),
            "pier": _build_pier(),
            "gateway": gateway,
            "rubble": pygame.transform.smoothscale(_load_trimmed(27), (94, 54)),
            "parapet": pygame.transform.smoothscale(_load_trimmed(25), (96, 38)),
            "broken_step": pygame.transform.smoothscale(_load_trimmed(26), (96, 38)),
        }

        self.stalactites = [
            pygame.transform.smoothscale(_load_trimmed(17), (94, 78)),
            pygame.transform.smoothscale(_load_trimmed(18), (94, 112)),
        ]

        self.entrance_image = gateway.copy()
        self.entrance_image.fill(
            (185, 195, 205, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.exit_image = gateway.copy()
        self.exit_image.fill(
            (235, 150, 145, 255), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.entrance_image_rect = self.entrance_image.get_rect(
            midbottom=(88, CATACOMB_FLOOR_Y + 4)
        )
        self.exit_rect = pygame.Rect(9160, 600 - 150, 96, 150)
        self.exit_image_rect = self.exit_image.get_rect(
            midbottom=(self.exit_rect.centerx, 600 + 4)
        )

        checkpoint = _build_checkpoint_totem()
        self.checkpoint_inactive = checkpoint.copy()
        self.checkpoint_inactive.fill(
            (140, 118, 122, 225), special_flags=pygame.BLEND_RGBA_MULT
        )
        self.checkpoint_active = checkpoint.copy()
        self.checkpoint_active.fill(
            (255, 196, 156, 255), special_flags=pygame.BLEND_RGBA_MULT
        )

    @property
    def collision_rects(self) -> list[pygame.Rect]:
        barriers = [self.boss_barrier] if self.boss_arena_locked else []
        return self.ground_segments + self.boundaries + barriers

    @property
    def one_way_platforms(self) -> list[pygame.Rect]:
        return self.floating_platforms

    @property
    def respawn_point(self) -> pygame.Vector2:
        return self.checkpoints[self.active_checkpoint].copy()

    def update_checkpoint(self, player_rect: pygame.Rect, dt: float) -> None:
        if self.checkpoint_glow_remaining > 0.0:
            self.checkpoint_glow_remaining = max(
                0.0, self.checkpoint_glow_remaining - dt
            )
            if self.checkpoint_glow_remaining == 0.0:
                self.checkpoint_glow_index = None

        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            if index <= self.active_checkpoint:
                continue
            trigger = pygame.Rect(
                round(checkpoint.x) - 90,
                round(checkpoint.y) - 150,
                180,
                260,
            )
            if player_rect.colliderect(trigger):
                self.active_checkpoint = index
                self.checkpoint_glow_index = index
                self.checkpoint_glow_remaining = CHECKPOINT_GLOW_DURATION
                break

    def reached_exit(self, player_rect: pygame.Rect) -> bool:
        return player_rect.colliderect(self.exit_rect)

    def set_boss_arena_locked(self, locked: bool) -> None:
        self.boss_arena_locked = locked

    def draw(self, surface: pygame.Surface, camera_x: int, camera_y: int = 0) -> None:
        viewport = pygame.Rect(camera_x, camera_y, SCREEN_WIDTH, SCREEN_HEIGHT)
        self._draw_stalactites(surface, camera_x, camera_y)
        self._draw_decorations(surface, camera_x, camera_y, foreground=False)
        self._draw_entrance_and_exit(surface, camera_x, camera_y)
        self._draw_checkpoints(surface, camera_x, camera_y)

        for index, ground in enumerate(self.ground_segments):
            if ground.colliderect(viewport):
                self._draw_ground_segment(surface, ground, camera_x, camera_y, index)
        for index, platform in enumerate(self.floating_platforms):
            if platform.colliderect(viewport):
                image = self.platform_sprites[self.platform_variants[index]]
                surface.blit(image, (platform.x - camera_x, platform.y - camera_y))

    def draw_foreground(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int = 0,
        actor_rects: tuple[pygame.Rect, ...] = (),
    ) -> None:
        self._draw_decorations(surface, camera_x, camera_y, foreground=True)
        self._draw_arena_ground_lip(surface, camera_x, camera_y)
        if self.boss_arena_locked:
            self._draw_boss_barrier(surface, camera_x, camera_y)

    def _draw_arena_ground_lip(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        """Redraw the floor edge over actors so boss bases remain underground."""
        lip_depth = 18
        viewport = pygame.Rect(camera_x, camera_y, SCREEN_WIDTH, SCREEN_HEIGHT)
        for segment_index, ground in enumerate(self.ground_segments):
            if ground.right < FINAL_BOSS_ARENA_LEFT or not ground.colliderect(
                viewport
            ):
                continue
            screen_rect = ground.move(-camera_x, -camera_y)
            clip_rect = pygame.Rect(
                screen_rect.left,
                screen_rect.top,
                screen_rect.width,
                lip_depth,
            ).clip(surface.get_rect())
            if clip_rect.width <= 0 or clip_rect.height <= 0:
                continue
            previous_clip = surface.get_clip()
            surface.set_clip(clip_rect)
            x = screen_rect.left
            column = 0
            while x < screen_rect.right:
                tile = self.ground_cap_tiles[
                    (segment_index * 7 + column * 3)
                    % len(self.ground_cap_tiles)
                ]
                surface.blit(tile, (x, screen_rect.top))
                x += GROUND_TILE_WIDTH
                column += 1
            surface.set_clip(previous_clip)

    def _draw_boss_barrier(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        screen_x = self.boss_barrier.centerx - camera_x
        top = 72 - camera_y
        bottom = FINAL_BOSS_GROUND_Y - camera_y
        if screen_x < -60 or screen_x > SCREEN_WIDTH + 60:
            return

        height = max(1, bottom - top)
        curtain = pygame.Surface((68, height), pygame.SRCALPHA)
        pulse = pygame.time.get_ticks() * 0.006
        for y in range(0, height, 12):
            sway = round(math.sin(pulse + y * 0.055) * 7)
            alpha = 125 + round(45 * math.sin(pulse * 0.8 + y * 0.031))
            pygame.draw.circle(
                curtain,
                (142, 12, 25, max(70, min(190, alpha))),
                (34 + sway, y),
                18,
            )
            pygame.draw.circle(
                curtain,
                (225, 35, 45, 95),
                (30 + sway, y + 3),
                7,
            )
        surface.blit(curtain, (screen_x - 34, top))

    def _draw_ground_segment(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        camera_x: int,
        camera_y: int,
        segment_index: int,
    ) -> None:
        screen_rect = rect.move(-camera_x, -camera_y)
        previous_clip = surface.get_clip()
        surface.set_clip(screen_rect.clip(surface.get_rect()))

        x = screen_rect.left
        column = 0
        while x < screen_rect.right:
            tile = self.ground_cap_tiles[
                (segment_index * 7 + column * 3) % len(self.ground_cap_tiles)
            ]
            surface.blit(tile, (x, screen_rect.top))
            x += GROUND_TILE_WIDTH
            column += 1

        row = 1
        y = screen_rect.top + GROUND_CAP_HEIGHT
        while y < screen_rect.bottom:
            x = screen_rect.left
            column = 0
            while x < screen_rect.right:
                sub_tile = self.ground_sub_tiles[
                    (segment_index * 11 + row * 5 + column) % len(self.ground_sub_tiles)
                ]
                surface.blit(sub_tile, (x, y))
                x += GROUND_TILE_WIDTH
                column += 1
            y += GROUND_SUB_HEIGHT
            row += 1

        surface.set_clip(previous_clip)

    def _draw_stalactites(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        top_y = -6 - round(camera_y * 0.45)
        for index, world_x in enumerate(range(420, LEVEL_FIVE_WIDTH - 400, 680)):
            screen_x = world_x - camera_x
            if screen_x < -140 or screen_x > SCREEN_WIDTH + 140:
                continue
            image = self.stalactites[index % len(self.stalactites)]
            surface.blit(image, (screen_x, top_y))

    def _draw_decorations(
        self,
        surface: pygame.Surface,
        camera_x: int,
        camera_y: int,
        *,
        foreground: bool,
    ) -> None:
        for spec in DECORATION_LAYOUT:
            if spec.foreground != foreground:
                continue
            image = self.decorations[spec.asset]
            if spec.flip:
                image = pygame.transform.flip(image, True, False)
            rect = image.get_rect(
                midbottom=(spec.x - camera_x, spec.floor_y - camera_y + 4)
            )
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(image, rect)

    def _draw_checkpoints(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for index, checkpoint in enumerate(self.checkpoints[1:], start=1):
            image = (
                self.checkpoint_active
                if index <= self.active_checkpoint
                else self.checkpoint_inactive
            )
            rect = image.get_rect(
                midbottom=(
                    round(checkpoint.x - camera_x),
                    round(checkpoint.y + 72 - camera_y + 2),
                )
            )
            if rect.right < 0 or rect.left > SCREEN_WIDTH:
                continue
            if (
                self.checkpoint_glow_index == index
                and self.checkpoint_glow_remaining > 0.0
            ):
                elapsed = CHECKPOINT_GLOW_DURATION - self.checkpoint_glow_remaining
                pulse = math.sin(math.pi * elapsed / CHECKPOINT_GLOW_DURATION)
                glow = image.copy()
                glow.fill((65, 36, 18, 0), special_flags=pygame.BLEND_RGBA_ADD)
                glow.set_alpha(round(120 * max(0.0, pulse)))
                for offset in ((-4, 0), (4, 0), (0, -4), (0, 4)):
                    surface.blit(glow, rect.move(*offset))
            surface.blit(image, rect)

    def _draw_entrance_and_exit(
        self, surface: pygame.Surface, camera_x: int, camera_y: int
    ) -> None:
        for image, world_rect in (
            (self.entrance_image, self.entrance_image_rect),
            (self.exit_image, self.exit_image_rect),
        ):
            rect = world_rect.move(-camera_x, -camera_y)
            if rect.right >= 0 and rect.left <= SCREEN_WIDTH:
                surface.blit(image, rect)
