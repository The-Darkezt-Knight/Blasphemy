"""Main application loop for Blasphemy."""

import ctypes
import math
from pathlib import Path
import sys

import pygame

from audio import AudioManager
from background import RuinedVillageBackground
from boss import KingSlime
from camera import Camera
from catacomb_background import CatacombBackground
from cathedral_background import CathedralBackground
from combat import resolve_player_melee_attack
from crypt_background import CryptBackground
from database import DEFAULT_DB_PATH, GameDatabase
from dummy import TrainingDummy
from effects import (
    AnimatedEffect,
    FloatingDamageNumber,
    load_damaged_frames,
    load_explosion_frames,
    load_slash_frames,
)
from enemy import create_level_one_enemies
from final_boss import FinalBoss
from giant_frog_boss import GiantFrog
from level import Level
from level_five import LevelFive
from level_five_enemies import create_level_five_enemies
from level_four import LevelFour
from level_four_enemies import create_level_four_enemies
from level_three import LevelThree
from level_three_enemies import create_level_three_enemies
from level_two import LevelTwo
from level_two_enemies import create_level_two_enemies
from menu_ui import MenuController
from ossuary_background import OssuaryBackground
from player import Player
from settings import (
    DEATH_MODAL_TIMEOUT,
    DEBUG_BACKGROUND_COLOR,
    FPS,
    FULLSCREEN,
    HITBOX_COLOR,
    PLAYER_ATTACK_HITSTOP,
    PLAYER_HURT_HITSTOP,
    PIT_DAMAGE,
    PIT_DEATH_Y,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SFX_PROXIMITY_MARGIN,
    TEXT_COLOR,
    TITLE,
)


def _enable_dpi_awareness() -> None:
    """Prevent Windows display scaling from magnifying and clipping the window."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass


class Game:
    def __init__(
        self,
        *,
        death_modal_timeout: float = DEATH_MODAL_TIMEOUT,
        db_path: str | Path = DEFAULT_DB_PATH,
    ) -> None:
        _enable_dpi_awareness()
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.fullscreen = FULLSCREEN
        self.screen = self._create_display()
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 27)
        self.damage_font = pygame.font.Font(None, 36)
        self.large_font = pygame.font.Font(None, 64)
        self.menu_title_font = pygame.font.SysFont("georgia", 96, bold=True)
        self.credits_title_font = pygame.font.SysFont("georgia", 64, bold=True)
        self.credits_name_font = pygame.font.SysFont("georgia", 40, bold=True)
        self.credits_header_font = pygame.font.SysFont("georgia", 22, bold=True)
        self.menu_button_font = pygame.font.Font(None, 42)
        self.modal_button_font = pygame.font.Font(None, 32)
        self.running = True
        self.state = "menu"
        self.selected_level = 1
        self.level_complete = False
        self.show_debug = False
        self.damage_numbers: list[FloatingDamageNumber] = []
        self.damage_number_sequence = 0
        self.world_effects: list[AnimatedEffect] = []
        self._last_slash_attack_id = 0
        self.hitstop_remaining = 0.0
        self.exit_prompt_remaining = 0.0
        self.death_modal_timeout = death_modal_timeout
        self.death_modal_remaining = death_modal_timeout
        self.credits_elapsed = 0.0
        self.credits_scroll_y = float(SCREEN_HEIGHT + 70)
        self.credits_finished = False

        self.death_modal_rect = pygame.Rect(0, 0, 480, 300)
        self.death_modal_rect.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        self.restart_button = pygame.Rect(0, 0, 320, 50)
        self.restart_button.center = (
            SCREEN_WIDTH // 2,
            self.death_modal_rect.centery + 18,
        )
        self.menu_button = pygame.Rect(0, 0, 320, 50)
        self.menu_button.center = (
            SCREEN_WIDTH // 2,
            self.death_modal_rect.centery + 82,
        )
        self.pause_modal_rect = pygame.Rect(0, 0, 480, 430)
        self.pause_modal_rect.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
        self.pause_music_button = pygame.Rect(0, 0, 340, 46)
        self.pause_sfx_button = pygame.Rect(0, 0, 340, 46)
        self.pause_resume_button = pygame.Rect(0, 0, 340, 46)
        self.pause_menu_button = pygame.Rect(0, 0, 340, 46)
        self.pause_exit_button = pygame.Rect(0, 0, 340, 46)
        for index, button in enumerate(
            (
                self.pause_resume_button,
                self.pause_menu_button,
                self.pause_music_button,
                self.pause_sfx_button,
                self.pause_exit_button,
            )
        ):
            button.center = (
                SCREEN_WIDTH // 2,
                self.pause_modal_rect.top + 112 + index * 58,
            )
        self.credits_menu_button = pygame.Rect(0, 0, 320, 50)
        self.credits_menu_button.center = (
            SCREEN_WIDTH // 2,
            SCREEN_HEIGHT // 2 + 120,
        )
        self.menu_background = self._create_menu_background()

        self.background: (
            RuinedVillageBackground
            | CryptBackground
            | OssuaryBackground
            | CathedralBackground
            | CatacombBackground
            | None
        ) = None
        self.level: Level | LevelTwo | LevelThree | LevelFour | LevelFive | None = None
        self.player: Player | None = None
        self.dummy: TrainingDummy | None = None
        self.enemies = []
        self.boss: KingSlime | GiantFrog | FinalBoss | None = None
        self.camera: Camera | None = None
        self.db = GameDatabase(db_path)
        self.audio = AudioManager()
        audio_settings = self.db.get_audio_settings()
        self.audio.apply_settings(
            music_volume=audio_settings.music_volume,
            sfx_volume=audio_settings.sfx_volume,
            music_muted=audio_settings.music_muted,
            sfx_muted=audio_settings.sfx_muted,
        )
        self.menu_ui = MenuController(
            self.db,
            self.audio,
            on_start_level=self._start_game,
            on_exit=self._request_exit,
        )

    def _request_exit(self) -> None:
        self.running = False

    def _apply_developer_mob_overrides(self) -> None:
        active_player = self.menu_ui.active_player
        if active_player is None or not active_player.is_developer:
            return
        mob_stats = self.db.get_mob_stats()
        for enemy in self.enemies:
            mob_key = getattr(enemy, "mob_key", "")
            stats = mob_stats.get(mob_key)
            if stats is not None and hasattr(enemy, "apply_dev_stats"):
                enemy.apply_dev_stats(stats)
        if self.boss is not None:
            boss_key = getattr(self.boss, "mob_key", "")
            stats = mob_stats.get(boss_key)
            if stats is not None and hasattr(self.boss, "apply_dev_stats"):
                self.boss.apply_dev_stats(stats)

    def _record_level_passed(self, level_number: int) -> None:
        active_player = self.menu_ui.active_player
        if active_player is None:
            return
        updated = self.db.mark_level_passed(active_player.id, level_number)
        self.menu_ui.active_player = updated

    def _load_game(self) -> None:
        """Create or reset gameplay resources for the selected level."""
        self.level_complete = False
        self.damage_numbers.clear()
        self.damage_number_sequence = 0
        self.world_effects.clear()
        self._last_slash_attack_id = 0
        self.hitstop_remaining = 0.0
        self.exit_prompt_remaining = 0.0
        self.death_modal_remaining = self.death_modal_timeout
        self.credits_elapsed = 0.0
        self.credits_scroll_y = float(SCREEN_HEIGHT + 70)
        self.credits_finished = False

        if self.selected_level == 1:
            self.background = RuinedVillageBackground()
            self.level = Level()
            self.dummy = TrainingDummy()
            self.enemies = create_level_one_enemies()
            self.boss = KingSlime()
        elif self.selected_level == 2:
            self.background = CryptBackground()
            self.level = LevelTwo()
            self.dummy = None
            self.enemies = create_level_two_enemies()
            self.boss = None
        elif self.selected_level == 3:
            self.background = OssuaryBackground()
            self.level = LevelThree()
            self.dummy = None
            self.enemies = create_level_three_enemies()
            self.boss = GiantFrog()
        elif self.selected_level == 4:
            self.background = CathedralBackground()
            self.level = LevelFour()
            self.dummy = None
            self.enemies = create_level_four_enemies()
            self.boss = None
        else:
            self.background = CatacombBackground()
            self.level = LevelFive()
            self.dummy = None
            self.enemies = create_level_five_enemies()
            self.boss = FinalBoss()

        self._apply_developer_mob_overrides()
        self.player = Player(tuple(map(round, self.level.spawn_point)))
        self.camera = Camera(self.level.world_width)
        self.audio.stop_all_sfx()
        self.audio.start_level_music()

    def _create_menu_background(self) -> pygame.Surface:
        background = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        top_color = (8, 10, 17)
        bottom_color = (29, 18, 20)
        for y in range(SCREEN_HEIGHT):
            blend = y / max(1, SCREEN_HEIGHT - 1)
            color = tuple(
                round(start + (end - start) * blend)
                for start, end in zip(top_color, bottom_color)
            )
            pygame.draw.line(background, color, (0, y), (SCREEN_WIDTH, y))

        pygame.draw.circle(background, (46, 28, 31), (160, 690), 360)
        pygame.draw.circle(background, (32, 24, 29), (1130, 720), 430)
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (0, 0, 0, 55), overlay.get_rect(), width=28)
        background.blit(overlay, (0, 0))
        return background

    def _create_display(self) -> pygame.Surface:
        flags = pygame.SCALED | (
            pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE
        )
        return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)

    def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self._handle_events()
            self._update(dt)
            self._draw()
        if self.audio is not None:
            self.audio.stop_music()
        self.db.close()
        pygame.quit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif (
                event.type == pygame.KEYDOWN
                and event.key == pygame.K_F11
            ):
                self.fullscreen = not self.fullscreen
                self.screen = self._create_display()
            elif self.state == "menu":
                self.menu_ui.handle_event(event)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.state == "playing":
                        self._pause_game()
                    elif self.state == "paused":
                        self._resume_game()
                    elif self.state == "ending_credits":
                        self._return_to_menu()
                    else:
                        self.running = False
                elif event.key == pygame.K_RETURN and self.state == "ending_credits":
                    self._return_to_menu()
                elif event.key == pygame.K_F3:
                    self.show_debug = not self.show_debug
                elif (
                    self.state != "playing"
                    or (self.boss is not None and self.boss.is_intro_active)
                    or self.level_complete
                ):
                    continue
                elif event.key == pygame.K_SPACE:
                    self.player.request_jump()
                elif event.key in (pygame.K_LCTRL, pygame.K_RCTRL):
                    self.player.request_slide()
                elif event.key == pygame.K_j:
                    self.player.request_attack()
                elif event.key == pygame.K_v and self.dummy is not None:
                    self.dummy.toggle(
                        self.player.rect, self.player.facing, self.level.world_width
                    )
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == "game_over":
                    if self.restart_button.collidepoint(event.pos):
                        self._restart_game()
                    elif self.menu_button.collidepoint(event.pos):
                        self._return_to_menu()
                elif self.state == "paused":
                    if self.pause_music_button.collidepoint(event.pos):
                        self.audio.toggle_music_mute()
                        self.menu_ui.persist_audio_settings()
                    elif self.pause_sfx_button.collidepoint(event.pos):
                        self.audio.toggle_sfx_mute()
                        self.menu_ui.persist_audio_settings()
                    elif self.pause_resume_button.collidepoint(event.pos):
                        self._resume_game()
                    elif self.pause_menu_button.collidepoint(event.pos):
                        self._return_to_menu()
                    elif self.pause_exit_button.collidepoint(event.pos):
                        self.running = False
                elif self.state == "ending_credits":
                    if self.credits_finished and self.credits_menu_button.collidepoint(
                        event.pos
                    ):
                        self._return_to_menu()
                elif (
                    self.state == "playing"
                    and not (
                        self.boss is not None and self.boss.is_intro_active
                    )
                    and not self.level_complete
                ):
                    self.player.request_attack()

    def _start_game(self, level_number: int) -> None:
        self.selected_level = level_number
        self._draw_loading_screen()
        self._load_game()
        self.state = "playing"

    def _restart_game(self) -> None:
        self._load_game()
        self.state = "playing"

    def _pause_game(self) -> None:
        if self.player is not None:
            self.player.clear_requests()
        if self.audio is not None:
            self.audio.stop_all_sfx()
        self.state = "paused"

    def _resume_game(self) -> None:
        self.state = "playing"

    def _start_ending_cutscene(self) -> None:
        if self.player is not None:
            self.player.clear_requests()
        if self.audio is not None:
            self.audio.stop_all_sfx()
        self.level_complete = False
        self.credits_elapsed = 0.0
        self.credits_scroll_y = float(SCREEN_HEIGHT + 70)
        self.credits_finished = False
        self.state = "ending_credits"

    def _return_to_menu(self) -> None:
        if self.audio is not None:
            self.audio.stop_all_sfx()
            self.audio.stop_music()
        self.level_complete = False
        self.damage_numbers.clear()
        self.world_effects.clear()
        self._last_slash_attack_id = 0
        self.hitstop_remaining = 0.0
        self.exit_prompt_remaining = 0.0
        self.credits_elapsed = 0.0
        self.credits_scroll_y = float(SCREEN_HEIGHT + 70)
        self.credits_finished = False
        self.menu_ui.refresh_active_player()
        self.state = "menu"

    def _draw_loading_screen(self) -> None:
        self.screen.blit(self.menu_background, (0, 0))
        message = self.font.render(
            f"Loading Level {self.selected_level}...", True, (205, 194, 188)
        )
        self.screen.blit(
            message,
            message.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)),
        )
        pygame.display.flip()

    def _update(self, dt: float) -> None:
        if self.state == "menu":
            self.menu_ui.update(dt)
            return
        if self.state == "paused":
            return
        if self.state == "ending_credits":
            self.credits_elapsed += dt
            if self.background is not None:
                self.background.update(dt)
            keys = pygame.key.get_pressed()
            scroll_speed = (
                150.0 if (keys[pygame.K_SPACE] or keys[pygame.K_DOWN]) else 56.0
            )
            closing_offset = 834.0
            stop_scroll_y = float(SCREEN_HEIGHT // 2 - 45) - closing_offset
            if self.credits_scroll_y > stop_scroll_y:
                self.credits_scroll_y = max(
                    stop_scroll_y, self.credits_scroll_y - scroll_speed * dt
                )
            if self.credits_scroll_y <= stop_scroll_y:
                self.credits_finished = True
            return
        if self.state == "game_over":
            self.death_modal_remaining = max(0.0, self.death_modal_remaining - dt)
            if self.death_modal_remaining <= 0.0:
                self.running = False
            return
        if self.state == "dying":
            self.background.update(dt)
            self.player.update_death(
                self.level.collision_rects,
                self.level.one_way_platforms,
                dt,
            )
            self._update_damage_numbers(dt)
            self._update_world_effects(dt)
            if self.player.death_animation_finished:
                self.death_modal_remaining = self.death_modal_timeout
                self.state = "game_over"
            return
        if self.hitstop_remaining > 0.0:
            self.hitstop_remaining = max(0.0, self.hitstop_remaining - dt)
            return
        self.exit_prompt_remaining = max(0.0, self.exit_prompt_remaining - dt)

        if self.boss is not None and self.boss.is_intro_active:
            self.background.update(dt)
            self.player.clear_requests()
            self.boss.update(
                self.player.rect,
                self.level.collision_rects,
                self.level.one_way_platforms,
                self.level.ground_segments,
                self.camera.offset_y,
                dt,
            )
            self.camera.update(self.player.rect, dt)
            return

        self.background.update(dt)
        if not self.level_complete:
            self.player.update(
                pygame.key.get_pressed(),
                self.level.collision_rects,
                dt,
                one_way_rects=self.level.one_way_platforms,
            )
            if self.player.just_attacked:
                self.audio.play_sword_slash()
            if self.player.attack_cancelled:
                self.audio.stop_sword_slash()
            if (
                self.player.active_attack_hitbox is not None
                and self.player.attack_id != self._last_slash_attack_id
            ):
                self._last_slash_attack_id = self.player.attack_id
                self._spawn_player_slash_effect()

            if self.boss is not None and self.boss.check_trigger(
                self.player.rect, self.camera.offset_y
            ):
                self.player.clear_requests()
                self._disable_enemies()
                if hasattr(self.level, "set_boss_arena_locked"):
                    self.level.set_boss_arena_locked(True)
                return

            if self.dummy is not None:
                self.dummy.update(
                    self.level.collision_rects,
                    dt,
                    one_way_rects=self.level.one_way_platforms,
                )
            enemies_enabled = self.boss is None or (
                not self.boss.is_fight_active and not self.boss.defeated
            )
            if enemies_enabled:
                for enemy in self.enemies:
                    enemy.update(
                        self.player.rect,
                        self.level.collision_rects,
                        self.level.one_way_platforms,
                        dt,
                    )
            if self.boss is not None:
                self.boss.update(
                    self.player.rect,
                    self.level.collision_rects,
                    self.level.one_way_platforms,
                    self.level.ground_segments,
                    self.camera.offset_y,
                    dt,
                )
                if self.boss.defeated and hasattr(
                    self.level, "set_boss_arena_locked"
                ):
                    self.level.set_boss_arena_locked(False)

            targets = []
            if self.dummy is not None:
                targets.append(self.dummy)
            if enemies_enabled:
                targets.extend(self.enemies)
            if self.boss is not None:
                targets.append(self.boss)
                targets.extend(getattr(self.boss, "damage_targets", ()))
            hits = resolve_player_melee_attack(self.player, tuple(targets))
            for hit in hits:
                self._spawn_damage_number(hit.amount, hit.position)
            if hits:
                self.hitstop_remaining = max(
                    self.hitstop_remaining, PLAYER_ATTACK_HITSTOP
                )

            if enemies_enabled:
                for enemy in self.enemies:
                    for attack_hitbox, attack_damage, attack_kind in enemy.active_attack_hitboxes:
                        if attack_hitbox.colliderect(self.player.rect):
                            source_rect = (
                                attack_hitbox
                                if attack_kind == "projectile"
                                else enemy.rect
                            )
                            if self._damage_player_from(source_rect, attack_damage):
                                enemy.on_hit_player(self.player)
                                self._spawn_damaged_effect(self.player.rect.center)
                            if (
                                attack_kind == "projectile"
                                and getattr(enemy, "projectile_explodes_on_hit", False)
                            ):
                                self._spawn_explosion_effect(attack_hitbox.center)
                            enemy.consume_active_attack_kind(attack_kind)
                self._resolve_enemy_body_collisions()

            if self.boss is not None:
                for boss_hitbox, damage in self.boss.active_attacks:
                    if boss_hitbox.colliderect(self.player.rect):
                        if self._damage_player_from(boss_hitbox, damage):
                            self._spawn_damaged_effect(self.player.rect.center)
                        break

            self._flush_combat_sfx()
            self._resolve_level_hazards()

            self.level.update_checkpoint(self.player.rect, dt)
            player_died = self._handle_falls_and_defeat()
            if player_died:
                self.player.start_death()
                if self.player.attack_cancelled:
                    self.audio.stop_sword_slash()
                self.state = "dying"
                return

            if self.level.reached_exit(self.player.rect):
                if self.boss is None or self.boss.defeated:
                    self._record_level_passed(self.selected_level)
                    if self.selected_level == 5:
                        self._start_ending_cutscene()
                        return
                    self._start_game(self.selected_level + 1)
                    return
                else:
                    self.exit_prompt_remaining = 1.6
        self._update_damage_numbers(dt)
        self._update_world_effects(dt)
        self.camera.update(self.player.rect, dt)

    def _update_damage_numbers(self, dt: float) -> None:
        for damage_number in self.damage_numbers:
            damage_number.update(dt)
        self.damage_numbers = [
            damage_number
            for damage_number in self.damage_numbers
            if damage_number.alive
        ]

    def _update_world_effects(self, dt: float) -> None:
        for effect in self.world_effects:
            effect.update(dt)
        self.world_effects = [
            effect for effect in self.world_effects if effect.alive
        ]

    def _spawn_player_slash_effect(self) -> None:
        if self.player is None:
            return
        attack_kind = self.player.attack_kind
        is_horizontal = attack_kind in ("attack", "crouch_attack")
        slash_kind = "horizontal" if is_horizontal else "upward"
        flip_y = attack_kind in ("attack3", "jump_attack")
        offset_y = 6 if attack_kind == "crouch_attack" else -6
        position = pygame.Vector2(
            self.player.rect.centerx + self.player.facing * 14,
            self.player.rect.centery + offset_y,
        )
        self.world_effects.append(
            AnimatedEffect(
                load_slash_frames(slash_kind),
                position,
                fps=20.0,
                flip_x=self.player.facing < 0,
                flip_y=flip_y,
            )
        )

    def _spawn_damaged_effect(self, center: tuple[int, int]) -> None:
        self.world_effects.append(
            AnimatedEffect(
                load_damaged_frames(),
                pygame.Vector2(center),
                fps=18.0,
            )
        )

    def _spawn_explosion_effect(self, center: tuple[int, int]) -> None:
        self.world_effects.append(
            AnimatedEffect(
                load_explosion_frames(),
                pygame.Vector2(center),
                fps=16.0,
            )
        )

    def _disable_enemies(self) -> None:
        for enemy in self.enemies:
            enemy.active = False
            enemy.visible = False
            enemy.consume_sfx_events()
        if self.audio is not None:
            self.audio.stop_all_sfx()

    def _is_within_audio_range(self, world_x: int) -> bool:
        left = self.camera.offset_x - SFX_PROXIMITY_MARGIN
        right = self.camera.offset_x + SCREEN_WIDTH + SFX_PROXIMITY_MARGIN
        return left <= world_x <= right

    def _flush_combat_sfx(self) -> None:
        if self.audio is None:
            return
        for enemy in self.enemies:
            events = enemy.consume_sfx_events()
            if not events:
                continue
            in_range = self._is_within_audio_range(enemy.rect.centerx)
            owner_id = id(enemy)
            for action, key in events:
                if action == "stop":
                    self.audio.stop_sfx(key, owner_id=owner_id)
                elif action == "play" and (in_range or key == "bomb_explode"):
                    self.audio.play_sfx(key, owner_id=owner_id)
        if self.boss is not None and hasattr(self.boss, "consume_sfx_events"):
            owner_id = id(self.boss)
            for action, key in self.boss.consume_sfx_events():
                if action == "stop":
                    self.audio.stop_sfx(key, owner_id=owner_id)
                elif action == "play":
                    self.audio.play_sfx(key, owner_id=owner_id)

    def _resolve_level_hazards(self) -> None:
        hazard_rects = getattr(self.level, "hazard_rects", ())
        hazard_damage = getattr(self.level, "hazard_damage", 0)
        for hazard in hazard_rects:
            if hazard.colliderect(self.player.rect):
                self._damage_player_from(hazard, hazard_damage)
                break

    def _damage_player_from(self, source_rect: pygame.Rect, amount: int) -> bool:
        knockback_direction = (
            1 if self.player.rect.centerx >= source_rect.centerx else -1
        )
        if self.player.take_damage(
            amount,
            knockback_direction=knockback_direction,
        ):
            self._spawn_damage_number(
                self.player.last_damage_taken,
                pygame.Vector2(
                    self.player.rect.centerx,
                    self.player.rect.top,
                ),
                color=(225, 72, 72),
            )
            self.hitstop_remaining = max(
                self.hitstop_remaining, PLAYER_HURT_HITSTOP
            )
            return True
        return False

    def _spawn_damage_number(
        self,
        amount: int,
        position: pygame.Vector2,
        *,
        color: tuple[int, int, int] = (242, 194, 92),
    ) -> None:
        horizontal_offsets = (-12, 0, 12)
        offset_x = horizontal_offsets[
            self.damage_number_sequence % len(horizontal_offsets)
        ]
        self.damage_number_sequence += 1
        self.damage_numbers.append(
            FloatingDamageNumber(
                amount,
                position + pygame.Vector2(offset_x, -8),
                color=color,
            )
        )

    def _handle_falls_and_defeat(self) -> bool:
        if self.player.rect.top > PIT_DEATH_Y:
            self.player.take_damage(PIT_DAMAGE, bypass_invulnerability=True)
            if self.player.health <= 0:
                return True
            self.player.respawn(self.level.respawn_point, restore_health=False)
            self.camera.reset_vertical()
            return False
        if self.player.health <= 0:
            return True
        return False

    def _resolve_enemy_body_collisions(self) -> None:
        """Block grounded overlap except while sliding or dashing through enemies."""
        if self.player.sliding or self.player.dashing:
            return
        for enemy in self.enemies:
            if (
                not enemy.active
                or not enemy.visible
                or not enemy.grounded
                or not self.player.grounded
                or not self.player.rect.colliderect(enemy.rect)
            ):
                continue
            if self.player.rect.centerx < enemy.rect.centerx:
                self.player.rect.right = enemy.rect.left
            else:
                self.player.rect.left = enemy.rect.right
            self.player.position.x = float(self.player.rect.x)
            self.player.velocity.x = 0.0

    def _draw(self) -> None:
        if self.state == "menu":
            self._draw_menu()
            pygame.display.flip()
            return
        if self.state == "ending_credits":
            self._draw_ending_credits()
            pygame.display.flip()
            return

        camera_x = self.camera.offset_x
        camera_y = self.camera.offset_y
        if self.boss is not None:
            shake_x, shake_y = self.boss.camera_shake_offset
            camera_x += shake_x
            camera_y += shake_y
        self.background.draw(self.screen, camera_x, camera_y)
        if self.boss is not None and hasattr(self.boss, "draw_background"):
            self.boss.draw_background(self.screen, camera_x, camera_y)
        self.level.draw(self.screen, camera_x, camera_y)
        for enemy in self.enemies:
            enemy.draw(self.screen, camera_x, camera_y)
        if self.boss is not None:
            self.boss.draw(self.screen, camera_x, camera_y)
        if self.dummy is not None:
            self.dummy.draw(self.screen, camera_x, camera_y)
        self.player.draw(self.screen, camera_x, camera_y)
        for effect in self.world_effects:
            effect.draw(self.screen, camera_x, camera_y)
        foreground_actors = [
            self.player.rect,
            *(enemy.rect for enemy in self.enemies if enemy.visible),
        ]
        if self.boss is not None and self.boss.visible:
            foreground_actors.append(self.boss.rect)
        self.level.draw_foreground(
            self.screen,
            camera_x,
            camera_y,
            actor_rects=tuple(foreground_actors),
        )
        for damage_number in self.damage_numbers:
            damage_number.draw(
                self.screen, self.damage_font, camera_x, camera_y
            )
        if self.show_debug:
            self._draw_dummy_hurtbox(camera_x, camera_y)
            self._draw_enemy_hitboxes(camera_x, camera_y)
            self._draw_attack_hitbox(camera_x, camera_y)
        self._draw_health_bar()
        if self.boss is not None and self.boss.is_hud_visible:
            self._draw_boss_health_bar()
        if (
            self.boss is not None
            and self.exit_prompt_remaining > 0.0
            and not self.boss.defeated
            and not self.level_complete
        ):
            self._draw_exit_prompt()
        if self.show_debug:
            self._draw_debug_panel()
        if self.level_complete:
            self._draw_level_complete()
        if self.state == "paused":
            self._draw_pause_modal()
        if self.state == "game_over":
            self._draw_death_modal()
        pygame.display.flip()

    def _draw_menu(self) -> None:
        self.menu_ui.draw(self.screen, self.menu_background)

    def _draw_button(
        self,
        rect: pygame.Rect,
        text: str,
        font: pygame.font.Font,
        *,
        enabled: bool = True,
    ) -> None:
        hovered = enabled and rect.collidepoint(pygame.mouse.get_pos())
        if enabled:
            button_color = (126, 42, 48) if hovered else (83, 31, 37)
            border_color = (226, 177, 143) if hovered else (153, 116, 101)
            text_color = (242, 232, 218)
        else:
            button_color = (32, 31, 38)
            border_color = (65, 62, 72)
            text_color = (102, 98, 108)
        shadow_rect = rect.move(0, 5)
        pygame.draw.rect(self.screen, (7, 6, 9), shadow_rect, border_radius=5)
        pygame.draw.rect(self.screen, button_color, rect, border_radius=5)
        pygame.draw.rect(self.screen, border_color, rect, width=2, border_radius=5)
        label = font.render(text, True, text_color)
        self.screen.blit(label, label.get_rect(center=rect.center))

    def _draw_death_modal(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 7, 10, 175))
        self.screen.blit(overlay, (0, 0))

        modal_surface = pygame.Surface(self.death_modal_rect.size, pygame.SRCALPHA)
        modal_surface.fill((14, 15, 22, 240))
        self.screen.blit(modal_surface, self.death_modal_rect.topleft)
        pygame.draw.rect(
            self.screen,
            (153, 116, 101),
            self.death_modal_rect,
            width=2,
            border_radius=8,
        )

        title = self.large_font.render("YOU DIED", True, (208, 68, 72))
        self.screen.blit(
            title,
            title.get_rect(
                center=(SCREEN_WIDTH // 2, self.death_modal_rect.top + 52)
            ),
        )

        seconds_left = max(0, math.ceil(self.death_modal_remaining))
        timer_label = self.font.render(
            f"Exiting game in {seconds_left}s", True, (205, 194, 188)
        )
        self.screen.blit(
            timer_label,
            timer_label.get_rect(
                center=(SCREEN_WIDTH // 2, self.death_modal_rect.top + 96)
            ),
        )

        self._draw_button(self.restart_button, "RESTART", self.modal_button_font)
        self._draw_button(
            self.menu_button, "RETURN TO MAIN MENU", self.modal_button_font
        )

        bar_width = self.death_modal_rect.width - 48
        bar_x = self.death_modal_rect.left + 24
        bar_y = self.death_modal_rect.bottom - 22
        pygame.draw.rect(self.screen, (45, 28, 32), (bar_x, bar_y, bar_width, 6))
        progress = (
            self.death_modal_remaining / self.death_modal_timeout
            if self.death_modal_timeout > 0
            else 0.0
        )
        fill_width = round(bar_width * max(0.0, min(1.0, progress)))
        pygame.draw.rect(self.screen, (177, 48, 57), (bar_x, bar_y, fill_width, 6))

    def _draw_pause_modal(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 7, 10, 175))
        self.screen.blit(overlay, (0, 0))

        modal_surface = pygame.Surface(self.pause_modal_rect.size, pygame.SRCALPHA)
        modal_surface.fill((14, 15, 22, 242))
        self.screen.blit(modal_surface, self.pause_modal_rect.topleft)
        pygame.draw.rect(
            self.screen,
            (153, 116, 101),
            self.pause_modal_rect,
            width=2,
            border_radius=8,
        )

        title = self.large_font.render("PAUSED", True, (226, 214, 202))
        self.screen.blit(
            title,
            title.get_rect(
                center=(SCREEN_WIDTH // 2, self.pause_modal_rect.top + 48)
            ),
        )

        music_muted = self.audio.music_muted if self.audio is not None else False
        sfx_muted = self.audio.sfx_muted if self.audio is not None else False
        music_label = "MUSIC: MUTED" if music_muted else "MUSIC: ON"
        sfx_label = "SLASH SFX: MUTED" if sfx_muted else "SLASH SFX: ON"

        self._draw_button(
            self.pause_resume_button, "RESUME", self.modal_button_font
        )
        self._draw_button(
            self.pause_menu_button, "RETURN TO MAIN MENU", self.modal_button_font
        )
        self._draw_button(
            self.pause_music_button, music_label, self.modal_button_font
        )
        self._draw_button(
            self.pause_sfx_button, sfx_label, self.modal_button_font
        )
        self._draw_button(
            self.pause_exit_button, "EXIT", self.modal_button_font
        )

    def _draw_health_bar(self) -> None:
        x, y, width, height = SCREEN_WIDTH - 330, 28, 285, 28
        pygame.draw.rect(
            self.screen, (17, 18, 21), (x - 4, y - 4, width + 8, height + 8)
        )
        pygame.draw.rect(self.screen, (70, 34, 38), (x, y, width, height))
        health_width = round(width * self.player.health / self.player.max_health)
        pygame.draw.rect(self.screen, (177, 48, 57), (x, y, health_width, height))
        label = self.font.render(
            f"Health  {self.player.health}/{self.player.max_health}", True, TEXT_COLOR
        )
        self.screen.blit(label, (x + 9, y + 3))

    def _draw_boss_health_bar(self) -> None:
        width, height = 480, 24
        x = (SCREEN_WIDTH - width) // 2
        y = SCREEN_HEIGHT - 56
        pygame.draw.rect(
            self.screen, (17, 18, 21), (x - 4, y - 4, width + 8, height + 8)
        )
        pygame.draw.rect(self.screen, (34, 42, 68), (x, y, width, height))
        health_width = round(width * self.boss.health / self.boss.max_health)
        pygame.draw.rect(
            self.screen, self.boss.hud_color, (x, y, health_width, height)
        )
        label = self.font.render(
            f"{self.boss.name}  {self.boss.health}/{self.boss.max_health}",
            True,
            TEXT_COLOR,
        )
        self.screen.blit(label, label.get_rect(center=(SCREEN_WIDTH // 2, y - 16)))

    def _draw_exit_prompt(self) -> None:
        message = self.font.render(
            self.boss.exit_prompt, True, TEXT_COLOR
        )
        box = message.get_rect(center=(SCREEN_WIDTH // 2, 86)).inflate(28, 16)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((12, 14, 20, 205))
        self.screen.blit(panel, box.topleft)
        pygame.draw.rect(self.screen, (95, 130, 200), box, width=2)
        self.screen.blit(message, message.get_rect(center=box.center))

    def _draw_debug_panel(self) -> None:
        boss_status = (
            f"{self.boss.name}: {self.boss.phase} "
            f"({self.boss.health}/{self.boss.max_health})"
            if self.boss is not None
            else "None"
        )
        lines = [
            f"Level: {self.selected_level}",
            f"State: {self.player.state.value}",
            f"World X: {self.player.rect.centerx}/{self.level.world_width}",
            f"Camera X: {self.camera.offset_x}",
            f"Camera Y: {self.camera.offset_y}",
            f"Checkpoint: {self.level.active_checkpoint + 1}/{len(self.level.checkpoints)}",
            f"Last fall: {self.player.last_fall_distance}px",
            f"Enemies active: {sum(enemy.active for enemy in self.enemies)}/{len(self.enemies)}",
            f"Boss: {boss_status}",
            f"FPS: {self.clock.get_fps():.0f}",
            "Move: A/D | Sprint: Shift | Crouch: C | Jump x2: Space | Slide/Dash: Ctrl",
            "Attack: J / Left Click | Dummy: V | Debug: F3 | Fullscreen: F11",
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

    def _draw_dummy_hurtbox(self, camera_x: int, camera_y: int) -> None:
        if self.dummy is None or not self.dummy.active:
            return
        pygame.draw.rect(
            self.screen,
            (224, 174, 72),
            self.dummy.rect.move(-camera_x, -camera_y),
            width=2,
        )

    def _draw_attack_hitbox(self, camera_x: int, camera_y: int) -> None:
        hitbox = self.player.attack_hitbox
        if hitbox is None:
            return
        width = 3 if self.player.active_attack_hitbox is not None else 1
        pygame.draw.rect(
            self.screen,
            HITBOX_COLOR,
            hitbox.move(-camera_x, -camera_y),
            width=width,
        )

    def _draw_enemy_hitboxes(self, camera_x: int, camera_y: int) -> None:
        for enemy in self.enemies:
            if not enemy.visible:
                continue
            pygame.draw.rect(
                self.screen,
                (221, 95, 81),
                enemy.rect.move(-camera_x, -camera_y),
                width=2,
            )
            attack_hitbox = enemy.active_attack_hitbox
            if attack_hitbox is not None:
                pygame.draw.rect(
                    self.screen,
                    (239, 174, 65),
                    attack_hitbox.move(-camera_x, -camera_y),
                    width=2,
                )

        if self.boss is not None and self.boss.visible:
            pygame.draw.rect(
                self.screen,
                (79, 155, 245),
                self.boss.rect.move(-camera_x, -camera_y),
                width=2,
            )

    def _draw_level_complete(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 7, 8, 165))
        self.screen.blit(overlay, (0, 0))
        title = self.large_font.render("LEVEL COMPLETE", True, TEXT_COLOR)
        subtitles = {
            1: "The ruined village continues in the next development phase.",
            2: "You reached the end of the Forgotten Crypt preview.",
            3: "You crossed the silent halls of the Bone Ossuary.",
            4: "You climbed beyond the desecrated cathedral nave.",
            5: "You traversed the depths of the Crimson Catacombs.",
        }
        subtitle_text = subtitles.get(self.selected_level, "Level cleared.")
        subtitle = self.font.render(subtitle_text, True, TEXT_COLOR)
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 310)))
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 370)))

    def _draw_ending_credits(self) -> None:
        self.screen.blit(self.menu_background, (0, 0))
        if self.background is not None:
            backdrop = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            backdrop.fill((8, 5, 8, 125))
            self.screen.blit(backdrop, (0, 0))

        entries: list[tuple[str, str | int]] = [
            ("title", "BLASPHEMY"),
            ("subtitle", "The Crimson Catacombs Conquered"),
            ("spacer", 56),
            ("header", "CREATED BY"),
            ("spacer", 22),
            ("name", "Jose Raphael Pido"),
            ("name", "Bianca Pinonggan"),
            ("name", "Leizl Fuentebella"),
            ("name", "Joseph Dela Rama"),
            ("spacer", 320),
            ("closing", "Thank you for playing."),
        ]

        y = self.credits_scroll_y
        fade_band_top = 80
        fade_band_bottom = SCREEN_HEIGHT - 80
        for kind, value in entries:
            if kind == "spacer":
                y += int(value)
                continue
            text = str(value)
            if kind == "title":
                font = self.credits_title_font
                color = (229, 218, 200)
                step = 66
            elif kind == "subtitle":
                font = self.font
                color = (186, 134, 114)
                step = 36
            elif kind == "header":
                font = self.credits_header_font
                color = (196, 152, 108)
                step = 38
            elif kind == "name":
                font = self.credits_name_font
                color = (242, 236, 226)
                step = 74
            else:
                font = self.credits_name_font
                color = (224, 198, 152)
                step = 56

            if -70 <= y <= SCREEN_HEIGHT + 40:
                alpha = 255
                if y < fade_band_top + 60:
                    alpha = round(
                        255 * max(0.0, min(1.0, (y - fade_band_top + 20) / 80.0))
                    )
                elif y > fade_band_bottom - 60:
                    alpha = round(
                        255 * max(0.0, min(1.0, (fade_band_bottom + 20 - y) / 80.0))
                    )
                if alpha > 4:
                    shadow = font.render(text, True, (4, 4, 6))
                    rendered = font.render(text, True, color)
                    shadow.set_alpha(alpha)
                    rendered.set_alpha(alpha)
                    rect = rendered.get_rect(center=(SCREEN_WIDTH // 2, round(y)))
                    self.screen.blit(shadow, rect.move(3, 4))
                    self.screen.blit(rendered, rect)
                    if kind == "header":
                        line_surf = pygame.Surface((220, 2), pygame.SRCALPHA)
                        line_surf.fill((166, 126, 92, alpha))
                        self.screen.blit(
                            line_surf,
                            (SCREEN_WIDTH // 2 - 110, rect.bottom + 8),
                        )
            y += step

        # Cinematic letterbox framing
        pygame.draw.rect(self.screen, (4, 4, 6), (0, 0, SCREEN_WIDTH, 56))
        pygame.draw.rect(
            self.screen, (4, 4, 6), (0, SCREEN_HEIGHT - 56, SCREEN_WIDTH, 56)
        )

        if self.credits_finished:
            self._draw_button(
                self.credits_menu_button,
                "RETURN TO MAIN MENU",
                self.modal_button_font,
            )
        else:
            hint = self.font.render(
                "Hold SPACE to speed up  |  ESC to skip",
                True,
                (138, 128, 126),
            )
            self.screen.blit(
                hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 28))
            )

        if self.credits_elapsed < 1.0:
            fade = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            fade.fill((4, 4, 6, round(255 * (1.0 - self.credits_elapsed))))
            self.screen.blit(fade, (0, 0))




