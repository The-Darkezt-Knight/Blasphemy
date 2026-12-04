"""Audio loading and playback for level music and combat sound effects."""

from pathlib import Path
import time

import pygame

from settings import (
    BAT_SPIN_SFX_PATH,
    BLOOD_PIERCE_SFX_COOLDOWN,
    BLOOD_PIERCE_SFX_PATH,
    BOMB_EXPLODE_SFX_PATH,
    ENEMY_SWORD_SLASH_SFX_PATH,
    LEVEL_1_MUSIC_PATH,
    MUSIC_VOLUME,
    SFX_VOLUME,
    SWORD_SLASH_SFX_PATH,
    TENTACLE_SPLASH_SFX_COOLDOWN,
    TENTACLE_SPLASH_SFX_PATH,
)

ENEMY_SFX_PATHS: dict[str, str] = {
    "enemy_sword_slash": ENEMY_SWORD_SLASH_SFX_PATH,
    "bomb_explode": BOMB_EXPLODE_SFX_PATH,
    "bat_spin": BAT_SPIN_SFX_PATH,
    "tentacle_splash": TENTACLE_SPLASH_SFX_PATH,
    "tentacle_pierce": BLOOD_PIERCE_SFX_PATH,
}

SFX_COOLDOWNS: dict[str, float] = {
    "tentacle_splash": TENTACLE_SPLASH_SFX_COOLDOWN,
    "tentacle_pierce": BLOOD_PIERCE_SFX_COOLDOWN,
}

# The source recordings contain long reverb/tails. Boss attacks only need their
# initial transient, and limiting playback prevents several attacks from
# layering seconds of residual splash audio over one another.
SFX_MAX_TIMES_MS: dict[str, int] = {
    "tentacle_splash": 1100,
    "tentacle_pierce": 700,
}


class AudioManager:
    """Manages looping background music and one-shot sound effects."""

    def __init__(self) -> None:
        self.enabled = False
        self.sword_slash: pygame.mixer.Sound | None = None
        self.sfx: dict[str, pygame.mixer.Sound] = {}
        self._last_played: dict[str, float] = {}
        self._owned_channels: dict[tuple[str, int], pygame.mixer.Channel] = {}
        self.music_volume = MUSIC_VOLUME
        self.sfx_volume = SFX_VOLUME
        self.music_muted = False
        self.sfx_muted = False

        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init()
            except pygame.error:
                return

        self.enabled = True
        if pygame.mixer.get_num_channels() < 16:
            pygame.mixer.set_num_channels(16)

        slash_path = Path(SWORD_SLASH_SFX_PATH)
        if slash_path.is_file():
            self.sword_slash = pygame.mixer.Sound(slash_path)
            self.sword_slash.set_volume(self.sfx_volume)

        for key, raw_path in ENEMY_SFX_PATHS.items():
            sfx_path = Path(raw_path)
            if sfx_path.is_file():
                sound = pygame.mixer.Sound(sfx_path)
                sound.set_volume(self.sfx_volume)
                self.sfx[key] = sound

    def apply_settings(
        self,
        *,
        music_volume: float,
        sfx_volume: float,
        music_muted: bool,
        sfx_muted: bool,
    ) -> None:
        self.music_muted = music_muted
        self.sfx_muted = sfx_muted
        self.set_music_volume(music_volume)
        self.set_sfx_volume(sfx_volume)
        if self.sfx_muted:
            self.stop_all_sfx()

    def set_music_volume(self, volume: float) -> float:
        self.music_volume = max(0.0, min(1.0, float(volume)))
        if self.enabled:
            pygame.mixer.music.set_volume(
                0.0 if self.music_muted else self.music_volume
            )
        return self.music_volume

    def set_sfx_volume(self, volume: float) -> float:
        self.sfx_volume = max(0.0, min(1.0, float(volume)))
        if self.sword_slash is not None:
            self.sword_slash.set_volume(self.sfx_volume)
        for sound in self.sfx.values():
            sound.set_volume(self.sfx_volume)
        return self.sfx_volume

    def start_level_music(self, path: str | Path = LEVEL_1_MUSIC_PATH) -> None:
        if not self.enabled:
            return
        music_path = Path(path)
        if not music_path.is_file():
            return
        pygame.mixer.music.load(music_path)
        pygame.mixer.music.set_volume(0.0 if self.music_muted else self.music_volume)
        pygame.mixer.music.play(loops=-1)

    def toggle_music_mute(self) -> bool:
        self.music_muted = not self.music_muted
        if self.enabled:
            pygame.mixer.music.set_volume(
                0.0 if self.music_muted else self.music_volume
            )
        return self.music_muted

    def toggle_sfx_mute(self) -> bool:
        self.sfx_muted = not self.sfx_muted
        if self.sfx_muted:
            self.stop_all_sfx()
        return self.sfx_muted

    def play_sword_slash(self) -> None:
        if (
            self.enabled
            and not self.sfx_muted
            and self.sword_slash is not None
        ):
            self.sword_slash.play()

    def stop_sword_slash(self) -> None:
        if self.enabled and self.sword_slash is not None:
            self.sword_slash.stop()

    def play_sfx(self, key: str, *, owner_id: int | None = None) -> None:
        if not self.enabled or self.sfx_muted:
            return
        sound = self.sfx.get(key)
        if sound is None:
            return
        cooldown = SFX_COOLDOWNS.get(key, 0.0)
        now = time.monotonic()
        elapsed = now - self._last_played.get(key, -cooldown)
        if cooldown > 0.0 and elapsed < cooldown:
            return
        channel = sound.play(maxtime=SFX_MAX_TIMES_MS.get(key, 0))
        self._last_played[key] = now
        if owner_id is not None and channel is not None:
            self._owned_channels[(key, owner_id)] = channel

    def stop_sfx(self, key: str, *, owner_id: int | None = None) -> None:
        if not self.enabled:
            return
        sound = self.sfx.get(key)
        if sound is None:
            return
        if owner_id is not None:
            channel = self._owned_channels.pop((key, owner_id), None)
            if channel is not None and channel.get_sound() is sound:
                channel.stop()
            return
        sound.stop()
        for tracked_key in [
            pair for pair in self._owned_channels if pair[0] == key
        ]:
            self._owned_channels.pop(tracked_key, None)

    def stop_all_sfx(self) -> None:
        self.stop_sword_slash()
        if not self.enabled:
            return
        for sound in self.sfx.values():
            sound.stop()
        self._owned_channels.clear()

    def stop_music(self) -> None:
        if self.enabled:
            pygame.mixer.music.stop()
