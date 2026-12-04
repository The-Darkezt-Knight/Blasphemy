"""Short-lived world-space visual effects and shared effect asset loaders."""

from dataclasses import dataclass
from pathlib import Path
import struct

import pygame


DAMAGE_NUMBER_DURATION = 0.75
DAMAGE_NUMBER_RISE_SPEED = 68.0
DAMAGE_NUMBER_DECELERATION = 42.0
DAMAGE_NUMBER_COLOR = (242, 194, 92)
DAMAGE_NUMBER_OUTLINE = (35, 22, 18)

_BOLT_CACHE: list[pygame.Surface] | None = None
_BOSS_DEATH_CACHE: dict[tuple[int, int], list[pygame.Surface]] = {}
_DAMAGED_CACHE: list[pygame.Surface] | None = None
_EXPLOSION_CACHE: list[pygame.Surface] | None = None
_SLASH_CACHE: dict[str, list[pygame.Surface]] = {}


def _lzw_decode(min_code_size: int, compressed: bytes, expected_len: int) -> list[int]:
    clear_code = 1 << min_code_size
    end_code = clear_code + 1
    code_size = min_code_size + 1
    next_code = end_code + 1
    dictionary: list[list[int]] = [[i] for i in range(clear_code)] + [[], []]

    bit_buffer = 0
    bits_in_buffer = 0
    byte_idx = 0
    output: list[int] = []
    prev_entry: list[int] | None = None

    while len(output) < expected_len:
        mask = (1 << code_size) - 1
        while bits_in_buffer < code_size:
            if byte_idx >= len(compressed):
                return output
            bit_buffer |= compressed[byte_idx] << bits_in_buffer
            bits_in_buffer += 8
            byte_idx += 1
        code = bit_buffer & mask
        bit_buffer >>= code_size
        bits_in_buffer -= code_size

        if code == clear_code:
            code_size = min_code_size + 1
            next_code = end_code + 1
            dictionary = [[i] for i in range(clear_code)] + [[], []]
            prev_entry = None
            continue
        if code == end_code:
            break

        if code < len(dictionary):
            entry = dictionary[code]
        elif code == next_code and prev_entry is not None:
            entry = prev_entry + [prev_entry[0]]
        else:
            break

        output.extend(entry)
        if prev_entry is not None and next_code < 4096:
            dictionary.append(prev_entry + [entry[0]])
            next_code += 1
            if next_code == (1 << code_size) and code_size < 12:
                code_size += 1
        prev_entry = entry

    return output


def _read_gif_subblocks(data: bytes, pos: int) -> tuple[bytes, int]:
    chunks: list[bytes] = []
    while pos < len(data):
        size = data[pos]
        pos += 1
        if size == 0:
            break
        chunks.append(data[pos : pos + size])
        pos += size
    return b"".join(chunks), pos


def _load_gif_frames(path: Path, target_size: tuple[int, int]) -> list[pygame.Surface]:
    data = path.read_bytes()
    if data[:6] not in (b"GIF87a", b"GIF89a"):
        raise ValueError(f"Unsupported GIF header in {path}")

    width, height, packed, _, _ = struct.unpack_from("<HHBBB", data, 6)
    pos = 13
    global_palette: list[tuple[int, int, int]] = []
    if packed & 0x80:
        gct_count = 1 << ((packed & 0x07) + 1)
        global_palette = [
            (data[pos + i * 3], data[pos + i * 3 + 1], data[pos + i * 3 + 2])
            for i in range(gct_count)
        ]
        pos += 3 * gct_count

    canvas = pygame.Surface((width, height), pygame.SRCALPHA)
    canvas.fill((0, 0, 0, 0))
    frames: list[pygame.Surface] = []
    disposal = 0
    trans_index: int | None = None

    while pos < len(data):
        marker = data[pos]
        pos += 1
        if marker == 0x3B:
            break
        if marker == 0x21:
            label = data[pos]
            pos += 1
            if label == 0xF9:
                block_size = data[pos]
                gce_packed = data[pos + 1]
                disposal = (gce_packed >> 2) & 0x07
                trans_flag = bool(gce_packed & 0x01)
                trans_index = data[pos + 4] if trans_flag else None
                pos += 1 + block_size
                if pos < len(data) and data[pos] == 0:
                    pos += 1
            else:
                _, pos = _read_gif_subblocks(data, pos)
            continue
        if marker != 0x2C:
            continue

        left, top, img_w, img_h, img_packed = struct.unpack_from("<HHHHB", data, pos)
        pos += 9
        palette = global_palette
        if img_packed & 0x80:
            lct_count = 1 << ((img_packed & 0x07) + 1)
            palette = [
                (data[pos + i * 3], data[pos + i * 3 + 1], data[pos + i * 3 + 2])
                for i in range(lct_count)
            ]
            pos += 3 * lct_count

        min_code_size = data[pos]
        pos += 1
        compressed, pos = _read_gif_subblocks(data, pos)
        indices = _lzw_decode(min_code_size, compressed, img_w * img_h)

        previous_canvas = canvas.copy() if disposal == 3 else None
        patch = pygame.Surface((img_w, img_h), pygame.SRCALPHA)
        patch.fill((0, 0, 0, 0))

        interlaced = bool(img_packed & 0x40)
        if interlaced:
            row_order: list[int] = []
            for start, step in ((0, 8), (4, 8), (2, 4), (1, 2)):
                row_order.extend(range(start, img_h, step))
        else:
            row_order = list(range(img_h))

        patch.lock()
        idx = 0
        for y in row_order:
            for x in range(img_w):
                if idx >= len(indices):
                    break
                color_idx = indices[idx]
                idx += 1
                if trans_index is not None and color_idx == trans_index:
                    continue
                if color_idx < len(palette):
                    r, g, b = palette[color_idx]
                    patch.set_at((x, y), (r, g, b, 255))
        patch.unlock()

        canvas.blit(patch, (left, top))
        frames.append(pygame.transform.scale(canvas.copy(), target_size))

        if disposal == 2:
            canvas.fill((0, 0, 0, 0), pygame.Rect(left, top, img_w, img_h))
        elif disposal == 3 and previous_canvas is not None:
            canvas = previous_canvas
        disposal = 0
        trans_index = None

    return frames


def _load_numbered_pngs(
    folder: Path,
    pattern: str,
    target_size: tuple[int, int],
    *,
    flip_x: bool = False,
) -> list[pygame.Surface]:
    paths = sorted(folder.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"No frames matching '{pattern}' in {folder}")
    frames: list[pygame.Surface] = []
    for path in paths:
        surface = pygame.transform.scale(
            pygame.image.load(path).convert_alpha(), target_size
        )
        if flip_x:
            surface = pygame.transform.flip(surface, True, False)
        frames.append(surface)
    return frames


def load_bolt_frames() -> list[pygame.Surface]:
    """Load right-facing Cultist bolt projectile frames."""
    global _BOLT_CACHE
    if _BOLT_CACHE is None:
        _BOLT_CACHE = _load_numbered_pngs(
            Path("animations/effects/Bolt/sprites"),
            "bolt*.png",
            (72, 48),
            flip_x=True,
        )
    return _BOLT_CACHE


def load_boss_death_frames(
    target_size: tuple[int, int] = (240, 240),
) -> list[pygame.Surface]:
    """Load boss-death explosion frames scaled to target_size."""
    if target_size not in _BOSS_DEATH_CACHE:
        _BOSS_DEATH_CACHE[target_size] = _load_numbered_pngs(
            Path("animations/effects/Boss-death/Sprites"),
            "enemy-death*.png",
            target_size,
        )
    return _BOSS_DEATH_CACHE[target_size]


def load_damaged_frames() -> list[pygame.Surface]:
    """Load player damaged hit-spark frames."""
    global _DAMAGED_CACHE
    if _DAMAGED_CACHE is None:
        _DAMAGED_CACHE = _load_numbered_pngs(
            Path("animations/effects/damaged-effects/sprites"),
            "hits-3-*.png",
            (96, 96),
        )
    return _DAMAGED_CACHE


def load_explosion_frames() -> list[pygame.Surface]:
    """Load projectile/bomb explosion frames."""
    global _EXPLOSION_CACHE
    if _EXPLOSION_CACHE is None:
        _EXPLOSION_CACHE = _load_numbered_pngs(
            Path("animations/effects/explosion-1/Sprites"),
            "frame*.png",
            (120, 120),
        )
    return _EXPLOSION_CACHE


def load_slash_frames(kind: str) -> list[pygame.Surface]:
    """Load player slash frames ('horizontal' or 'upward')."""
    if kind not in _SLASH_CACHE:
        filename = (
            "slash-horizontal.gif" if kind == "horizontal" else "slash-upward.gif"
        )
        _SLASH_CACHE[kind] = _load_gif_frames(
            Path("animations/effects/slash-effects") / filename,
            (256, 192),
        )
    return _SLASH_CACHE[kind]


@dataclass
class AnimatedEffect:
    """One-shot (or looping) world-space sprite-frame effect."""

    frames: list[pygame.Surface]
    position: pygame.Vector2
    fps: float = 16.0
    flip_x: bool = False
    flip_y: bool = False
    anchor: str = "center"
    loop: bool = False
    elapsed: float = 0.0

    def update(self, dt: float) -> None:
        self.elapsed += dt

    @property
    def alive(self) -> bool:
        if self.loop:
            return True
        return int(self.elapsed * self.fps) < len(self.frames)

    def draw(
        self, surface: pygame.Surface, camera_x: int = 0, camera_y: int = 0
    ) -> None:
        if not self.alive:
            return
        index = int(self.elapsed * self.fps)
        if self.loop:
            index %= len(self.frames)
        else:
            index = min(len(self.frames) - 1, index)
        image = self.frames[index]
        if self.flip_x or self.flip_y:
            image = pygame.transform.flip(image, self.flip_x, self.flip_y)
        draw_pos = (
            round(self.position.x - camera_x),
            round(self.position.y - camera_y),
        )
        rect = image.get_rect(**{self.anchor: draw_pos})
        surface.blit(image, rect)


@dataclass
class FloatingDamageNumber:
    amount: int
    position: pygame.Vector2
    color: tuple[int, int, int] = DAMAGE_NUMBER_COLOR
    velocity_y: float = -DAMAGE_NUMBER_RISE_SPEED
    age: float = 0.0

    def update(self, dt: float) -> None:
        self.age += dt
        self.position.y += self.velocity_y * dt
        self.velocity_y = min(0.0, self.velocity_y + DAMAGE_NUMBER_DECELERATION * dt)

    @property
    def alive(self) -> bool:
        return self.age < DAMAGE_NUMBER_DURATION

    def draw(
        self,
        surface: pygame.Surface,
        font: pygame.font.Font,
        camera_x: int,
        camera_y: int,
    ) -> None:
        remaining = max(0.0, 1.0 - self.age / DAMAGE_NUMBER_DURATION)
        alpha = round(255 * remaining)
        label = font.render(str(self.amount), True, self.color)
        outline = font.render(str(self.amount), True, DAMAGE_NUMBER_OUTLINE)
        label.set_alpha(alpha)
        outline.set_alpha(alpha)
        center = (
            round(self.position.x - camera_x),
            round(self.position.y - camera_y),
        )
        rect = label.get_rect(center=center)
        for offset_x, offset_y in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            surface.blit(outline, rect.move(offset_x, offset_y))
        surface.blit(label, rect)
