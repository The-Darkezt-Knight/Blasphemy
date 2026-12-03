"""Reusable loading and playback for numbered PNG animation frames."""

from dataclasses import dataclass
from pathlib import Path
import re

import pygame

from settings import PLAYER_SPRITE_SIZE


@dataclass(frozen=True)
class AnimationSpec:
    folder: str
    prefix: str
    fps: float
    loop: bool = True
    max_frames: int | None = None


ANIMATION_SPECS = {
    "idle": AnimationSpec("idle", "idle", 8),
    "walk": AnimationSpec("walk", "walk", 10),
    "run": AnimationSpec("run", "run", 12),
    "jump": AnimationSpec("jump and fall", "jump", 10, loop=False),
    "crouch": AnimationSpec("crouch", "WarriorManCrouch", 14, loop=False, max_frames=3),
    "slide": AnimationSpec("slide", "slide", 20, loop=False),
    "attack": AnimationSpec("attack", "attack", 14, loop=False),
    "attack2": AnimationSpec("attack", "WarriorManAttack2", 14, loop=False),
    "attack3": AnimationSpec("attack", "WarriorManAttack3", 15, loop=False),
    "crouch_attack": AnimationSpec(
        "attack/crouch_attack", "WarriorManCrouchAttack", 16, loop=False
    ),
    "jump_attack": AnimationSpec(
        "attack/jump_attack", "WarriorManJumpAttack", 16, loop=False
    ),
    "death": AnimationSpec("death", "death", 10, loop=False),
}


def _frame_number(path: Path) -> int:
    """Return the trailing number so frame 10 sorts after frame 9."""
    match = re.search(r"_(\d+)\.png$", path.name, flags=re.IGNORECASE)
    if match is None:
        raise ValueError(f"Animation frame has no numeric suffix: {path}")
    return int(match.group(1))


class AnimationController:
    """Loads variable-length animations and controls the active frame."""

    def __init__(self, root: str | Path = "animations") -> None:
        self.root = Path(root)
        self.animations = {
            name: self._load_frames(spec) for name, spec in ANIMATION_SPECS.items()
        }
        self.current_name = "idle"
        self.frame_position = 0.0

    def _load_frames(self, spec: AnimationSpec) -> list[pygame.Surface]:
        folder = self.root / spec.folder
        paths = sorted(folder.glob(f"{spec.prefix}_*.png"), key=_frame_number)
        if spec.max_frames is not None:
            paths = paths[: spec.max_frames]
        if not paths:
            raise FileNotFoundError(
                f"No frames found for '{spec.prefix}' in {folder.as_posix()}"
            )

        frames: list[pygame.Surface] = []
        for path in paths:
            frame = pygame.image.load(path).convert_alpha()
            if frame.get_size() != (64, 64):
                raise ValueError(
                    f"Expected a 64x64 frame, got {frame.get_size()} for {path}"
                )
            frames.append(
                pygame.transform.scale(frame, (PLAYER_SPRITE_SIZE, PLAYER_SPRITE_SIZE))
            )
        return frames

    def play(self, name: str, *, restart: bool = False) -> None:
        if name not in self.animations:
            raise KeyError(f"Unknown animation: {name}")
        if name != self.current_name or restart:
            self.current_name = name
            self.frame_position = 0.0

    def update(self, dt: float) -> None:
        frames = self.animations[self.current_name]
        spec = ANIMATION_SPECS[self.current_name]
        self.frame_position += spec.fps * dt

        if spec.loop:
            self.frame_position %= len(frames)
        else:
            self.frame_position = min(self.frame_position, len(frames) - 1)

    def frame(self, facing: int) -> pygame.Surface:
        frames = self.animations[self.current_name]
        frame = frames[int(self.frame_position)]
        if facing < 0:
            return pygame.transform.flip(frame, True, False)
        return frame

    @property
    def frame_index(self) -> int:
        return int(self.frame_position)

    def frame_count(self, name: str) -> int:
        return len(self.animations[name])

    def duration(self, name: str) -> float:
        """Return the time needed to display every frame once."""
        return len(self.animations[name]) / ANIMATION_SPECS[name].fps

