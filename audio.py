"""Audio loading and playback for level music and combat sound effects."""

from pathlib import Path

import pygame

from settings import (
    LEVEL_1_MUSIC_PATH,
    MUSIC_VOLUME,
    SFX_VOLUME,
    SWORD_SLASH_SFX_PATH,
)


class AudioManager:
    """Manages looping background music and one-shot sound effects."""

    def __init__(self) -> None:
        self.enabled = False
        self.sword_slash: pygame.mixer.Sound | None = None

        if not pygame.mixer.get_init():
            try:
                pygame.mixer.init()
            except pygame.error:
                return

        self.enabled = True
        slash_path = Path(SWORD_SLASH_SFX_PATH)
        if slash_path.is_file():
            self.sword_slash = pygame.mixer.Sound(slash_path)
            self.sword_slash.set_volume(SFX_VOLUME)

    def start_level_music(self, path: str | Path = LEVEL_1_MUSIC_PATH) -> None:
        if not self.enabled:
            return
        music_path = Path(path)
        if not music_path.is_file():
            return
        pygame.mixer.music.load(music_path)
        pygame.mixer.music.set_volume(MUSIC_VOLUME)
        pygame.mixer.music.play(loops=-1)

    def play_sword_slash(self) -> None:
        if self.enabled and self.sword_slash is not None:
            self.sword_slash.play()

    def stop_sword_slash(self) -> None:
        if self.enabled and self.sword_slash is not None:
            self.sword_slash.stop()

    def stop_music(self) -> None:
        if self.enabled:
            pygame.mixer.music.stop()
