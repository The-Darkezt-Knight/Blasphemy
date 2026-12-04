"""Main menu, account switcher, settings, and developer mob-tuning UI."""

from collections.abc import Callable

import pygame

from audio import AudioManager
from database import (
    AudioSettings,
    GameDatabase,
    MAX_PLAYER_NAME_LENGTH,
    MOB_DEFINITIONS,
    MobStats,
    PlayerAccount,
)
from settings import SCREEN_HEIGHT, SCREEN_WIDTH

LEVEL_LABELS: dict[int, str] = {
    1: "LEVEL 1  —  RUINED VILLAGE",
    2: "LEVEL 2  —  FORGOTTEN CRYPT",
    3: "LEVEL 3  —  BONE OSSUARY",
    4: "LEVEL 4  —  HERETIC CATHEDRAL",
    5: "LEVEL 5  —  CRIMSON CATACOMBS",
}


class MenuController:
    """Renders and handles events for the main menu and its pop-up modals."""

    def __init__(
        self,
        db: GameDatabase,
        audio: AudioManager,
        *,
        on_start_level: Callable[[int], None],
        on_exit: Callable[[], None],
    ) -> None:
        self.db = db
        self.audio = audio
        self.on_start_level = on_start_level
        self.on_exit = on_exit

        self.title_font = pygame.font.SysFont("georgia", 96, bold=True)
        self.heading_font = pygame.font.SysFont("georgia", 38, bold=True)
        self.button_font = pygame.font.Font(None, 34)
        self.label_font = pygame.font.Font(None, 27)
        self.small_font = pygame.font.Font(None, 23)

        self.active_player: PlayerAccount | None = self.db.get_active_player()
        self.modal: str | None = None
        self.create_required = False

        self.cursor_timer = 0.0
        self.status_message = ""
        self.status_is_error = False

        # Text input state for player creation and renaming
        self.create_name_text = ""
        self.create_input_focused = True
        self.rename_text = self.active_player.name if self.active_player else ""
        self.rename_input_focused = False

        # Scroll and inline numeric input state for Developer mob editor
        self.mob_scroll_offset = 0
        self.editing_mob_cell: tuple[str, str] | None = None
        self.editing_mob_text = ""
        self.mob_stats_cache: dict[str, MobStats] = self.db.get_mob_stats()

        # Root main menu layout
        self.main_buttons: dict[str, pygame.Rect] = {}
        for key, center_y in (
            ("play", 290),
            ("continue", 360),
            ("settings", 430),
            ("exit", 500),
        ):
            rect = pygame.Rect(0, 0, 360, 52)
            rect.center = (SCREEN_WIDTH // 2, center_y)
            self.main_buttons[key] = rect

        self.player_badge_rect = pygame.Rect(SCREEN_WIDTH - 310, 24, 282, 46)

        if not self.db.has_non_developer_players():
            self.open_create_player(required=True)

    def refresh_active_player(self) -> None:
        self.active_player = self.db.get_active_player()
        if self.active_player is not None:
            self.rename_text = self.active_player.name

    def open_create_player(self, *, required: bool = False) -> None:
        self.modal = "create_player"
        self.create_required = required
        self.create_name_text = ""
        self.create_input_focused = True
        self._clear_status()

    def open_account_switcher(self) -> None:
        self.modal = "account_switcher"
        self.mob_scroll_offset = 0
        self._clear_status()

    def open_level_select(self) -> None:
        if self.active_player is None:
            self.open_create_player(required=True)
            return
        self.modal = "level_select"
        self._clear_status()

    def open_settings(self) -> None:
        self.modal = "settings"
        self.rename_text = self.active_player.name if self.active_player else ""
        self.rename_input_focused = False
        self._clear_status()

    def open_dev_mobs(self) -> None:
        if self.active_player is None or not self.active_player.is_developer:
            return
        self.modal = "dev_mobs"
        self.mob_scroll_offset = 0
        self.editing_mob_cell = None
        self.editing_mob_text = ""
        self.mob_stats_cache = self.db.get_mob_stats()
        self._clear_status()

    def _clear_status(self) -> None:
        self.status_message = ""
        self.status_is_error = False

    def _set_status(self, message: str, *, error: bool = False) -> None:
        self.status_message = message
        self.status_is_error = error

    def update(self, dt: float) -> None:
        self.cursor_timer = (self.cursor_timer + dt) % 1.0

    def persist_audio_settings(self) -> None:
        self.db.save_audio_settings(
            AudioSettings(
                music_volume=self.audio.music_volume,
                sfx_volume=self.audio.sfx_volume,
                music_muted=self.audio.music_muted,
                sfx_muted=self.audio.sfx_muted,
            )
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.modal == "create_player":
            self._handle_create_player_event(event)
        elif self.modal == "account_switcher":
            self._handle_account_switcher_event(event)
        elif self.modal == "level_select":
            self._handle_level_select_event(event)
        elif self.modal == "settings":
            self._handle_settings_event(event)
        elif self.modal == "dev_mobs":
            self._handle_dev_mobs_event(event)
        else:
            self._handle_root_menu_event(event)

    def _handle_root_menu_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.on_exit()
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        if self.player_badge_rect.collidepoint(event.pos):
            self.open_account_switcher()
            return
        if self.main_buttons["play"].collidepoint(event.pos):
            self.open_level_select()
        elif self.main_buttons["continue"].collidepoint(event.pos):
            if self.active_player is None:
                self.open_create_player(required=True)
            else:
                self.on_start_level(self.active_player.continue_level)
        elif self.main_buttons["settings"].collidepoint(event.pos):
            self.open_settings()
        elif self.main_buttons["exit"].collidepoint(event.pos):
            self.on_exit()

    # ------------------------------------------------------------------
    # Create Player modal
    # ------------------------------------------------------------------

    def _create_player_rects(self) -> dict[str, pygame.Rect]:
        modal = pygame.Rect(0, 0, 520, 310)
        modal.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        input_rect = pygame.Rect(modal.left + 44, modal.top + 128, modal.width - 88, 46)
        if self.create_required:
            submit_rect = pygame.Rect(0, 0, 220, 46)
            submit_rect.center = (modal.centerx, modal.bottom - 50)
            cancel_rect = pygame.Rect(0, 0, 0, 0)
        else:
            submit_rect = pygame.Rect(modal.centerx + 12, modal.bottom - 72, 180, 44)
            cancel_rect = pygame.Rect(modal.centerx - 192, modal.bottom - 72, 180, 44)
        return {
            "modal": modal,
            "input": input_rect,
            "submit": submit_rect,
            "cancel": cancel_rect,
        }

    def _submit_create_player(self) -> None:
        try:
            player = self.db.create_player(self.create_name_text, set_active=True)
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        self.active_player = player
        self.rename_text = player.name
        self.create_required = False
        self.modal = None
        self._clear_status()

    def _handle_create_player_event(self, event: pygame.event.Event) -> None:
        rects = self._create_player_rects()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE and not self.create_required:
                self.modal = "account_switcher"
                self._clear_status()
            elif event.key == pygame.K_RETURN:
                self._submit_create_player()
            elif event.key == pygame.K_BACKSPACE and self.create_input_focused:
                self.create_name_text = self.create_name_text[:-1]
            elif (
                self.create_input_focused
                and event.unicode
                and event.unicode.isprintable()
                and len(self.create_name_text) < MAX_PLAYER_NAME_LENGTH
            ):
                self.create_name_text += event.unicode
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if rects["input"].collidepoint(event.pos):
                self.create_input_focused = True
            elif rects["submit"].collidepoint(event.pos):
                self._submit_create_player()
            elif not self.create_required and rects["cancel"].collidepoint(event.pos):
                self.modal = "account_switcher"
                self._clear_status()

    # ------------------------------------------------------------------
    # Account Switcher modal
    # ------------------------------------------------------------------

    def _account_switcher_rects(
        self, accounts: list[PlayerAccount]
    ) -> tuple[pygame.Rect, list[tuple[PlayerAccount, pygame.Rect]], pygame.Rect, pygame.Rect]:
        modal = pygame.Rect(0, 0, 580, 490)
        modal.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        visible_rows = 5
        max_offset = max(0, len(accounts) - visible_rows)
        self.mob_scroll_offset = max(0, min(self.mob_scroll_offset, max_offset))

        row_rects: list[tuple[PlayerAccount, pygame.Rect]] = []
        start_y = modal.top + 96
        for slot, account in enumerate(
            accounts[self.mob_scroll_offset : self.mob_scroll_offset + visible_rows]
        ):
            rect = pygame.Rect(modal.left + 36, start_y + slot * 58, modal.width - 72, 48)
            row_rects.append((account, rect))

        new_btn = pygame.Rect(modal.left + 44, modal.bottom - 68, 240, 44)
        close_btn = pygame.Rect(modal.right - 224, modal.bottom - 68, 180, 44)
        return modal, row_rects, new_btn, close_btn

    def _handle_account_switcher_event(self, event: pygame.event.Event) -> None:
        accounts = self.db.list_players(include_developer=True)
        _, row_rects, new_btn, close_btn = self._account_switcher_rects(accounts)
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.modal = None
            return
        if event.type == pygame.MOUSEWHEEL:
            max_offset = max(0, len(accounts) - 5)
            self.mob_scroll_offset = max(
                0, min(max_offset, self.mob_scroll_offset - event.y)
            )
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        for account, rect in row_rects:
            if rect.collidepoint(event.pos):
                self.active_player = self.db.set_active_player(account.id)
                self.rename_text = self.active_player.name
                self.modal = None
                self._clear_status()
                return
        if new_btn.collidepoint(event.pos):
            self.open_create_player(required=False)
        elif close_btn.collidepoint(event.pos):
            self.modal = None

    # ------------------------------------------------------------------
    # Level Select modal (Play)
    # ------------------------------------------------------------------

    def _level_select_rects(
        self,
    ) -> tuple[pygame.Rect, dict[int, pygame.Rect], pygame.Rect]:
        modal = pygame.Rect(0, 0, 560, 470)
        modal.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        level_rects: dict[int, pygame.Rect] = {}
        for level_number in range(1, 6):
            rect = pygame.Rect(0, 0, 460, 50)
            rect.center = (modal.centerx, modal.top + 110 + (level_number - 1) * 60)
            level_rects[level_number] = rect
        back_btn = pygame.Rect(0, 0, 200, 44)
        back_btn.center = (modal.centerx, modal.bottom - 44)
        return modal, level_rects, back_btn

    def _handle_level_select_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.modal = None
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        _, level_rects, back_btn = self._level_select_rects()
        if back_btn.collidepoint(event.pos):
            self.modal = None
            return
        if self.active_player is None:
            return
        for level_number, rect in level_rects.items():
            if rect.collidepoint(event.pos) and self.active_player.is_level_unlocked(
                level_number
            ):
                self.modal = None
                self.on_start_level(level_number)
                return

    # ------------------------------------------------------------------
    # Settings modal
    # ------------------------------------------------------------------

    def _settings_rects(self) -> dict[str, pygame.Rect]:
        is_dev = bool(self.active_player and self.active_player.is_developer)
        modal_height = 490 if is_dev else 430
        modal = pygame.Rect(0, 0, 620, modal_height)
        modal.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)

        left_x = modal.left + 40
        bar_x = modal.left + 250
        bar_w = 180

        music_y = modal.top + 108
        sfx_y = modal.top + 178
        name_y = modal.top + 266

        rects: dict[str, pygame.Rect] = {
            "modal": modal,
            "music_minus": pygame.Rect(bar_x - 38, music_y - 16, 32, 32),
            "music_bar": pygame.Rect(bar_x, music_y - 8, bar_w, 16),
            "music_plus": pygame.Rect(bar_x + bar_w + 6, music_y - 16, 32, 32),
            "music_mute": pygame.Rect(modal.right - 134, music_y - 18, 96, 36),
            "sfx_minus": pygame.Rect(bar_x - 38, sfx_y - 16, 32, 32),
            "sfx_bar": pygame.Rect(bar_x, sfx_y - 8, bar_w, 16),
            "sfx_plus": pygame.Rect(bar_x + bar_w + 6, sfx_y - 16, 32, 32),
            "sfx_mute": pygame.Rect(modal.right - 134, sfx_y - 18, 96, 36),
            "name_input": pygame.Rect(left_x, name_y, 380, 42),
            "name_save": pygame.Rect(left_x + 394, name_y, 146, 42),
            "close": pygame.Rect(0, 0, 190, 44),
        }
        if is_dev:
            dev_btn = pygame.Rect(0, 0, 340, 44)
            dev_btn.center = (modal.centerx, modal.bottom - 108)
            rects["dev_mobs"] = dev_btn
        rects["close"].center = (modal.centerx, modal.bottom - 44)
        return rects

    def _adjust_music_volume(self, new_volume: float) -> None:
        self.audio.set_music_volume(new_volume)
        self.persist_audio_settings()

    def _adjust_sfx_volume(self, new_volume: float) -> None:
        self.audio.set_sfx_volume(new_volume)
        self.persist_audio_settings()
        if not self.audio.sfx_muted:
            self.audio.play_sword_slash()

    def _save_player_name(self) -> None:
        if self.active_player is None:
            return
        try:
            updated = self.db.rename_player(self.active_player.id, self.rename_text)
        except ValueError as exc:
            self._set_status(str(exc), error=True)
            return
        self.active_player = updated
        self.rename_text = updated.name
        self.rename_input_focused = False
        self._set_status("Player name updated.", error=False)

    def _handle_settings_event(self, event: pygame.event.Event) -> None:
        rects = self._settings_rects()
        is_dev = bool(self.active_player and self.active_player.is_developer)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.modal = None
                self._clear_status()
            elif self.rename_input_focused and not is_dev:
                if event.key == pygame.K_RETURN:
                    self._save_player_name()
                elif event.key == pygame.K_BACKSPACE:
                    self.rename_text = self.rename_text[:-1]
                elif (
                    event.unicode
                    and event.unicode.isprintable()
                    and len(self.rename_text) < MAX_PLAYER_NAME_LENGTH
                ):
                    self.rename_text += event.unicode
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        if rects["music_minus"].collidepoint(event.pos):
            self._adjust_music_volume(round(self.audio.music_volume - 0.1, 2))
        elif rects["music_plus"].collidepoint(event.pos):
            self._adjust_music_volume(round(self.audio.music_volume + 0.1, 2))
        elif rects["music_bar"].collidepoint(event.pos):
            ratio = (event.pos[0] - rects["music_bar"].left) / rects["music_bar"].width
            self._adjust_music_volume(ratio)
        elif rects["music_mute"].collidepoint(event.pos):
            self.audio.toggle_music_mute()
            self.persist_audio_settings()
        elif rects["sfx_minus"].collidepoint(event.pos):
            self._adjust_sfx_volume(round(self.audio.sfx_volume - 0.1, 2))
        elif rects["sfx_plus"].collidepoint(event.pos):
            self._adjust_sfx_volume(round(self.audio.sfx_volume + 0.1, 2))
        elif rects["sfx_bar"].collidepoint(event.pos):
            ratio = (event.pos[0] - rects["sfx_bar"].left) / rects["sfx_bar"].width
            self._adjust_sfx_volume(ratio)
        elif rects["sfx_mute"].collidepoint(event.pos):
            self.audio.toggle_sfx_mute()
            self.persist_audio_settings()
            if not self.audio.sfx_muted:
                self.audio.play_sword_slash()
        elif rects["name_input"].collidepoint(event.pos):
            self.rename_input_focused = not is_dev
        elif rects["name_save"].collidepoint(event.pos):
            if not is_dev:
                self._save_player_name()
        elif "dev_mobs" in rects and rects["dev_mobs"].collidepoint(event.pos):
            self.open_dev_mobs()
        elif rects["close"].collidepoint(event.pos):
            self.modal = None
            self._clear_status()
        else:
            self.rename_input_focused = False

    # ------------------------------------------------------------------
    # Developer Mob Stats Editor modal
    # ------------------------------------------------------------------

    def _dev_mobs_layout(self) -> tuple[pygame.Rect, list[dict[str, object]], dict[str, pygame.Rect]]:
        modal = pygame.Rect(0, 0, 880, 560)
        modal.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        visible_rows = 7
        max_offset = max(0, len(MOB_DEFINITIONS) - visible_rows)
        self.mob_scroll_offset = max(0, min(self.mob_scroll_offset, max_offset))

        rows: list[dict[str, object]] = []
        start_y = modal.top + 116
        col_x = {
            "health": modal.left + 290,
            "attack": modal.left + 475,
            "speed": modal.left + 660,
        }
        for slot, definition in enumerate(
            MOB_DEFINITIONS[self.mob_scroll_offset : self.mob_scroll_offset + visible_rows]
        ):
            y = start_y + slot * 48
            cells: dict[str, dict[str, pygame.Rect]] = {}
            for stat_name, x in col_x.items():
                cells[stat_name] = {
                    "minus": pygame.Rect(x, y, 28, 32),
                    "value": pygame.Rect(x + 32, y, 74, 32),
                    "plus": pygame.Rect(x + 110, y, 28, 32),
                }
            rows.append({"definition": definition, "y": y, "cells": cells})

        controls = {
            "scroll_up": pygame.Rect(modal.right - 92, modal.top + 74, 34, 28),
            "scroll_down": pygame.Rect(modal.right - 52, modal.top + 74, 34, 28),
            "reset": pygame.Rect(modal.left + 44, modal.bottom - 62, 210, 42),
            "back": pygame.Rect(modal.right - 224, modal.bottom - 62, 180, 42),
        }
        return modal, rows, controls

    def _commit_mob_cell_edit(self) -> None:
        if self.editing_mob_cell is None:
            return
        mob_key, stat_name = self.editing_mob_cell
        current = self.mob_stats_cache[mob_key]
        try:
            parsed = int(self.editing_mob_text) if self.editing_mob_text else 0
        except ValueError:
            parsed = 0
        if parsed >= 1:
            updated = self.db.save_mob_stat(
                mob_key,
                health=parsed if stat_name == "health" else current.health,
                attack=parsed if stat_name == "attack" else current.attack,
                speed=parsed if stat_name == "speed" else current.speed,
            )
            self.mob_stats_cache[mob_key] = updated
            self._set_status(f"Saved {updated.display_name}.", error=False)
        self.editing_mob_cell = None
        self.editing_mob_text = ""

    def _step_mob_stat(self, mob_key: str, stat_name: str, delta: int) -> None:
        self._commit_mob_cell_edit()
        current = self.mob_stats_cache[mob_key]
        health = current.health + (delta if stat_name == "health" else 0)
        attack = current.attack + (delta if stat_name == "attack" else 0)
        speed = current.speed + (delta if stat_name == "speed" else 0)
        updated = self.db.save_mob_stat(
            mob_key, health=health, attack=attack, speed=speed
        )
        self.mob_stats_cache[mob_key] = updated
        self._set_status(f"Saved {updated.display_name}.", error=False)

    def _handle_dev_mobs_event(self, event: pygame.event.Event) -> None:
        _, rows, controls = self._dev_mobs_layout()
        max_offset = max(0, len(MOB_DEFINITIONS) - 7)

        if event.type == pygame.KEYDOWN:
            if self.editing_mob_cell is not None:
                if event.key == pygame.K_RETURN:
                    self._commit_mob_cell_edit()
                elif event.key == pygame.K_ESCAPE:
                    self.editing_mob_cell = None
                    self.editing_mob_text = ""
                elif event.key == pygame.K_BACKSPACE:
                    self.editing_mob_text = self.editing_mob_text[:-1]
                elif event.unicode.isdigit() and len(self.editing_mob_text) < 4:
                    self.editing_mob_text += event.unicode
                return
            if event.key == pygame.K_ESCAPE:
                self.open_settings()
            elif event.key == pygame.K_UP:
                self.mob_scroll_offset = max(0, self.mob_scroll_offset - 1)
            elif event.key == pygame.K_DOWN:
                self.mob_scroll_offset = min(max_offset, self.mob_scroll_offset + 1)
            return

        if event.type == pygame.MOUSEWHEEL:
            self._commit_mob_cell_edit()
            self.mob_scroll_offset = max(
                0, min(max_offset, self.mob_scroll_offset - event.y)
            )
            return

        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return

        if controls["scroll_up"].collidepoint(event.pos):
            self._commit_mob_cell_edit()
            self.mob_scroll_offset = max(0, self.mob_scroll_offset - 1)
            return
        if controls["scroll_down"].collidepoint(event.pos):
            self._commit_mob_cell_edit()
            self.mob_scroll_offset = min(max_offset, self.mob_scroll_offset + 1)
            return
        if controls["reset"].collidepoint(event.pos):
            self.editing_mob_cell = None
            self.editing_mob_text = ""
            self.mob_stats_cache = self.db.reset_mob_stats()
            self._set_status("All mob stats reset to defaults.", error=False)
            return
        if controls["back"].collidepoint(event.pos):
            self._commit_mob_cell_edit()
            self.open_settings()
            return

        shift_held = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
        step_by_stat = {
            "health": 25 if shift_held else 5,
            "attack": 5 if shift_held else 1,
            "speed": 50 if shift_held else 10,
        }
        for row in rows:
            definition = row["definition"]
            cells = row["cells"]
            assert hasattr(definition, "key")
            for stat_name, cell_rects in cells.items():
                if cell_rects["minus"].collidepoint(event.pos):
                    self._step_mob_stat(
                        definition.key, stat_name, -step_by_stat[stat_name]
                    )
                    return
                if cell_rects["plus"].collidepoint(event.pos):
                    self._step_mob_stat(
                        definition.key, stat_name, step_by_stat[stat_name]
                    )
                    return
                if cell_rects["value"].collidepoint(event.pos):
                    self._commit_mob_cell_edit()
                    current = self.mob_stats_cache[definition.key]
                    self.editing_mob_cell = (definition.key, stat_name)
                    self.editing_mob_text = str(getattr(current, stat_name))
                    return

        self._commit_mob_cell_edit()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def draw(self, screen: pygame.Surface, background: pygame.Surface) -> None:
        screen.blit(background, (0, 0))

        title_shadow = self.title_font.render("BLASPHEMY", True, (3, 3, 5))
        title = self.title_font.render("BLASPHEMY", True, (220, 213, 204))
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 128))
        screen.blit(title_shadow, title_rect.move(4, 5))
        screen.blit(title, title_rect)

        subtitle = self.label_font.render(
            "Pilgrimage through the Forsaken Realms", True, (152, 141, 136)
        )
        screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 196)))

        # Top-right Current Player button
        player_name = (
            self.active_player.name if self.active_player is not None else "No Player"
        )
        badge_text = (
            f"Player: {player_name} [DEV]"
            if self.active_player is not None and self.active_player.is_developer
            else f"Player: {player_name}"
        )
        self._draw_button(
            screen,
            self.player_badge_rect,
            badge_text,
            self.small_font,
            enabled=self.modal is None,
        )

        # Main menu buttons
        allow_root_hover = self.modal is None
        has_player = self.active_player is not None
        self._draw_button(
            screen,
            self.main_buttons["play"],
            "PLAY",
            self.button_font,
            enabled=has_player,
            allow_hover=allow_root_hover,
        )
        continue_label = (
            f"CONTINUE  (LEVEL {self.active_player.continue_level})"
            if self.active_player is not None
            else "CONTINUE"
        )
        self._draw_button(
            screen,
            self.main_buttons["continue"],
            continue_label,
            self.button_font,
            enabled=has_player,
            allow_hover=allow_root_hover,
        )
        self._draw_button(
            screen,
            self.main_buttons["settings"],
            "SETTINGS",
            self.button_font,
            enabled=True,
            allow_hover=allow_root_hover,
        )
        self._draw_button(
            screen,
            self.main_buttons["exit"],
            "EXIT",
            self.button_font,
            enabled=True,
            allow_hover=allow_root_hover,
        )

        if self.active_player is not None:
            passed_count = sum(self.active_player.passed_levels)
            progress_text = (
                "Developer Mode: All 5 levels unlocked · Mob stats editable in Settings"
                if self.active_player.is_developer
                else f"Progress: {passed_count}/5 levels passed · Unlocked up to Level {self.active_player.max_unlocked_level}"
            )
            progress = self.small_font.render(progress_text, True, (166, 154, 148))
            screen.blit(
                progress, progress.get_rect(center=(SCREEN_WIDTH // 2, 575))
            )

        if self.modal == "create_player":
            self._draw_create_player_modal(screen)
        elif self.modal == "account_switcher":
            self._draw_account_switcher_modal(screen)
        elif self.modal == "level_select":
            self._draw_level_select_modal(screen)
        elif self.modal == "settings":
            self._draw_settings_modal(screen)
        elif self.modal == "dev_mobs":
            self._draw_dev_mobs_modal(screen)

    def _draw_modal_frame(
        self, screen: pygame.Surface, rect: pygame.Rect, heading: str
    ) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 7, 10, 185))
        screen.blit(overlay, (0, 0))

        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((14, 15, 22, 245))
        screen.blit(panel, rect.topleft)
        pygame.draw.rect(screen, (153, 116, 101), rect, width=2, border_radius=8)

        title = self.heading_font.render(heading, True, (226, 214, 202))
        screen.blit(title, title.get_rect(center=(rect.centerx, rect.top + 42)))

    def _draw_button(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        text: str,
        font: pygame.font.Font,
        *,
        enabled: bool = True,
        allow_hover: bool = True,
        highlighted: bool = False,
    ) -> None:
        hovered = enabled and allow_hover and rect.collidepoint(pygame.mouse.get_pos())
        if not enabled:
            button_color = (32, 31, 38)
            border_color = (65, 62, 72)
            text_color = (102, 98, 108)
        elif highlighted:
            button_color = (118, 48, 52) if hovered else (98, 40, 45)
            border_color = (232, 188, 138)
            text_color = (248, 240, 224)
        else:
            button_color = (126, 42, 48) if hovered else (83, 31, 37)
            border_color = (226, 177, 143) if hovered else (153, 116, 101)
            text_color = (242, 232, 218)

        pygame.draw.rect(screen, (7, 6, 9), rect.move(0, 4), border_radius=5)
        pygame.draw.rect(screen, button_color, rect, border_radius=5)
        pygame.draw.rect(screen, border_color, rect, width=2, border_radius=5)
        label = font.render(text, True, text_color)
        screen.blit(label, label.get_rect(center=rect.center))

    def _draw_text_input(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        text: str,
        *,
        focused: bool,
        disabled: bool = False,
        placeholder: str = "",
    ) -> None:
        bg_color = (24, 25, 32) if disabled else (18, 20, 28)
        border_color = (
            (72, 70, 82)
            if disabled
            else ((226, 177, 143) if focused else (130, 104, 96))
        )
        pygame.draw.rect(screen, bg_color, rect, border_radius=5)
        pygame.draw.rect(screen, border_color, rect, width=2, border_radius=5)

        if text:
            display_text = text
            text_color = (150, 146, 155) if disabled else (240, 232, 220)
        else:
            display_text = placeholder
            text_color = (112, 108, 118)
        if focused and not disabled and self.cursor_timer < 0.5:
            display_text = f"{text}|"
            text_color = (240, 232, 220)

        rendered = self.label_font.render(display_text, True, text_color)
        screen.blit(
            rendered,
            (rect.left + 14, rect.centery - rendered.get_height() // 2),
        )

    def _draw_status(self, screen: pygame.Surface, center_x: int, y: int) -> None:
        if not self.status_message:
            return
        color = (224, 92, 92) if self.status_is_error else (126, 208, 142)
        rendered = self.small_font.render(self.status_message, True, color)
        screen.blit(rendered, rendered.get_rect(center=(center_x, y)))

    def _draw_create_player_modal(self, screen: pygame.Surface) -> None:
        rects = self._create_player_rects()
        modal = rects["modal"]
        heading = "CREATE PLAYER" if self.create_required else "NEW ACCOUNT"
        self._draw_modal_frame(screen, modal, heading)

        prompt_text = (
            "No player found in the database. Enter a name to begin:"
            if self.create_required
            else "Enter a name for the new player account:"
        )
        prompt = self.small_font.render(prompt_text, True, (194, 184, 178))
        screen.blit(prompt, prompt.get_rect(center=(modal.centerx, modal.top + 96)))

        self._draw_text_input(
            screen,
            rects["input"],
            self.create_name_text,
            focused=self.create_input_focused,
            placeholder="Player name (max 20 chars)",
        )
        self._draw_status(screen, modal.centerx, modal.top + 194)
        self._draw_button(
            screen, rects["submit"], "CREATE ACCOUNT", self.small_font
        )
        if not self.create_required:
            self._draw_button(screen, rects["cancel"], "CANCEL", self.small_font)

    def _draw_account_switcher_modal(self, screen: pygame.Surface) -> None:
        accounts = self.db.list_players(include_developer=True)
        modal, row_rects, new_btn, close_btn = self._account_switcher_rects(accounts)
        self._draw_modal_frame(screen, modal, "SWITCH PLAYER")

        for account, rect in row_rects:
            is_active = (
                self.active_player is not None and account.id == self.active_player.id
            )
            if account.is_developer:
                summary = f"{account.name}  [DEV]  —  All 5 Levels · Mob Editor"
            else:
                passed = sum(account.passed_levels)
                summary = (
                    f"{account.name}  —  Passed {passed}/5 · Unlocked Lv {account.max_unlocked_level}"
                )
            if is_active:
                summary = f"●  {summary}"
            self._draw_button(
                screen,
                rect,
                summary,
                self.small_font,
                highlighted=is_active,
            )

        if len(accounts) > 5:
            hint = self.small_font.render(
                "Scroll mouse wheel to view more accounts", True, (148, 140, 138)
            )
            screen.blit(hint, hint.get_rect(center=(modal.centerx, modal.bottom - 92)))

        self._draw_button(screen, new_btn, "+ CREATE NEW PLAYER", self.small_font)
        self._draw_button(screen, close_btn, "CLOSE", self.small_font)

    def _draw_level_select_modal(self, screen: pygame.Surface) -> None:
        modal, level_rects, back_btn = self._level_select_rects()
        self._draw_modal_frame(screen, modal, "SELECT LEVEL")

        for level_number, rect in level_rects.items():
            unlocked = (
                self.active_player is not None
                and self.active_player.is_level_unlocked(level_number)
            )
            passed = (
                self.active_player is not None
                and self.active_player.passed_levels[level_number - 1]
            )
            suffix = ""
            if not unlocked:
                suffix = "  [LOCKED]"
            elif passed:
                suffix = "  [PASSED]"
            self._draw_button(
                screen,
                rect,
                f"{LEVEL_LABELS[level_number]}{suffix}",
                self.small_font,
                enabled=unlocked,
            )

        self._draw_button(screen, back_btn, "BACK", self.small_font)

    def _draw_volume_row(
        self,
        screen: pygame.Surface,
        label_text: str,
        y: int,
        left_x: int,
        minus_rect: pygame.Rect,
        bar_rect: pygame.Rect,
        plus_rect: pygame.Rect,
        mute_rect: pygame.Rect,
        volume: float,
        muted: bool,
    ) -> None:
        label = self.label_font.render(label_text, True, (222, 212, 202))
        screen.blit(label, (left_x, y - label.get_height() // 2))

        self._draw_button(screen, minus_rect, "-", self.label_font)
        pygame.draw.rect(screen, (32, 34, 44), bar_rect, border_radius=4)
        fill_width = round(bar_rect.width * max(0.0, min(1.0, volume)))
        fill_color = (96, 86, 92) if muted else (178, 66, 74)
        if fill_width > 0:
            pygame.draw.rect(
                screen,
                fill_color,
                (bar_rect.left, bar_rect.top, fill_width, bar_rect.height),
                border_radius=4,
            )
        pygame.draw.rect(screen, (153, 116, 101), bar_rect, width=2, border_radius=4)
        pct = self.small_font.render(f"{round(volume * 100)}%", True, (226, 216, 208))
        screen.blit(pct, pct.get_rect(center=(bar_rect.centerx, bar_rect.top - 14)))

        self._draw_button(screen, plus_rect, "+", self.label_font)
        self._draw_button(
            screen,
            mute_rect,
            "MUTED" if muted else "ON",
            self.small_font,
            highlighted=not muted,
        )

    def _draw_settings_modal(self, screen: pygame.Surface) -> None:
        rects = self._settings_rects()
        modal = rects["modal"]
        self._draw_modal_frame(screen, modal, "SETTINGS")
        is_dev = bool(self.active_player and self.active_player.is_developer)

        self._draw_volume_row(
            screen,
            "Background Sound",
            modal.top + 108,
            modal.left + 40,
            rects["music_minus"],
            rects["music_bar"],
            rects["music_plus"],
            rects["music_mute"],
            self.audio.music_volume,
            self.audio.music_muted,
        )
        self._draw_volume_row(
            screen,
            "Slashing Sound (SFX)",
            modal.top + 178,
            modal.left + 40,
            rects["sfx_minus"],
            rects["sfx_bar"],
            rects["sfx_plus"],
            rects["sfx_mute"],
            self.audio.sfx_volume,
            self.audio.sfx_muted,
        )

        name_heading = self.label_font.render(
            "Player Name" if not is_dev else "Player Name (Locked for Developer)",
            True,
            (222, 212, 202),
        )
        screen.blit(name_heading, (modal.left + 40, modal.top + 236))
        self._draw_text_input(
            screen,
            rects["name_input"],
            self.rename_text,
            focused=self.rename_input_focused,
            disabled=is_dev,
            placeholder="Enter new player name",
        )
        self._draw_button(
            screen,
            rects["name_save"],
            "SAVE NAME",
            self.small_font,
            enabled=not is_dev,
        )

        self._draw_status(screen, modal.centerx, modal.top + 328)
        if "dev_mobs" in rects:
            self._draw_button(
                screen,
                rects["dev_mobs"],
                "DEVELOPER: EDIT MOB STATS",
                self.small_font,
                highlighted=True,
            )
        self._draw_button(screen, rects["close"], "CLOSE", self.small_font)

    def _draw_dev_mobs_modal(self, screen: pygame.Surface) -> None:
        modal, rows, controls = self._dev_mobs_layout()
        self._draw_modal_frame(screen, modal, "DEVELOPER: MOB STATS")

        # Column headers
        headers = (
            ("MOB", modal.left + 44),
            ("HEALTH", modal.left + 330),
            ("ATTACK", modal.left + 515),
            ("SPEED", modal.left + 704),
        )
        for text, x in headers:
            rendered = self.small_font.render(text, True, (196, 160, 128))
            screen.blit(rendered, (x, modal.top + 82))

        self._draw_button(
            screen,
            controls["scroll_up"],
            "▲",
            self.small_font,
            enabled=self.mob_scroll_offset > 0,
        )
        self._draw_button(
            screen,
            controls["scroll_down"],
            "▼",
            self.small_font,
            enabled=self.mob_scroll_offset < max(0, len(MOB_DEFINITIONS) - 7),
        )

        for row in rows:
            definition = row["definition"]
            y = int(row["y"])
            cells = row["cells"]
            stats = self.mob_stats_cache[definition.key]

            name_surf = self.label_font.render(
                stats.display_name, True, (232, 224, 214)
            )
            screen.blit(name_surf, (modal.left + 44, y + 5))

            for stat_name, cell_rects in cells.items():
                self._draw_button(screen, cell_rects["minus"], "-", self.small_font)
                is_editing = self.editing_mob_cell == (definition.key, stat_name)
                val_rect = cell_rects["value"]
                pygame.draw.rect(
                    screen,
                    (28, 30, 42) if is_editing else (20, 22, 30),
                    val_rect,
                    border_radius=4,
                )
                pygame.draw.rect(
                    screen,
                    (226, 177, 143) if is_editing else (112, 92, 86),
                    val_rect,
                    width=2,
                    border_radius=4,
                )
                raw_val = (
                    self.editing_mob_text
                    if is_editing
                    else str(getattr(stats, stat_name))
                )
                if is_editing and self.cursor_timer < 0.5:
                    raw_val = f"{raw_val}|"
                val_surf = self.small_font.render(raw_val, True, (242, 232, 218))
                screen.blit(val_surf, val_surf.get_rect(center=val_rect.center))
                self._draw_button(screen, cell_rects["plus"], "+", self.small_font)

        hint = self.small_font.render(
            "Click a number to type, or hold Shift + +/- for larger steps",
            True,
            (148, 140, 138),
        )
        screen.blit(hint, hint.get_rect(center=(modal.centerx, modal.bottom - 94)))
        self._draw_status(screen, modal.centerx, modal.bottom - 74)
        self._draw_button(screen, controls["reset"], "RESET DEFAULTS", self.small_font)
        self._draw_button(screen, controls["back"], "BACK", self.small_font)
