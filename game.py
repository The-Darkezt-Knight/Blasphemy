"""Main application loop for the Blasphemy player prototype."""

import pygame

from level import Level
from player import Player
from settings import (
    BACKGROUND_COLOR,
    DEBUG_BACKGROUND_COLOR,
    FPS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    TEXT_COLOR,
    TITLE,
)


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 27)
        self.running = True

        self.level = Level()
        floor_top = self.level.platforms[0].top
        self.player = Player((100, floor_top - 72))

    def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self._handle_events()
            self._update(dt)
            self._draw()

        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_SPACE:
                    self.player.request_jump()
                elif event.key in (pygame.K_LCTRL, pygame.K_RCTRL):
                    self.player.request_slide()

    def _update(self, dt: float) -> None:
        self.player.update(
            pygame.key.get_pressed(), self.level.collision_rects, dt
        )

    def _draw(self) -> None:
        self.screen.fill(BACKGROUND_COLOR)
        self.level.draw(self.screen)
        self.player.draw(self.screen)
        self._draw_debug_panel()
        pygame.display.flip()

    def _draw_debug_panel(self) -> None:
        lines = [
            f"State: {self.player.state.value}",
            f"Animation: {self.player.animator.current_name}",
            f"Frame: {int(self.player.animator.frame_position) + 1}/"
            f"{self.player.animator.frame_count(self.player.animator.current_name)}",
            f"Velocity: ({self.player.velocity.x:.0f}, {self.player.velocity.y:.0f})",
            f"Grounded: {self.player.grounded}",
            f"Slide cooldown: {self.player.slide_cooldown_remaining:.2f}s",
            f"FPS: {self.clock.get_fps():.0f}",
            "Move: A/D or arrows | Sprint: Shift | Jump: Space",
            "Slide: Ctrl | Quit: Esc",
        ]

        rendered = [self.font.render(line, True, TEXT_COLOR) for line in lines]
        width = max(item.get_width() for item in rendered) + 24
        height = sum(item.get_height() for item in rendered) + 20
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill(DEBUG_BACKGROUND_COLOR)

        y = 10
        for item in rendered:
            panel.blit(item, (12, y))
            y += item.get_height()
        self.screen.blit(panel, (16, 16))

