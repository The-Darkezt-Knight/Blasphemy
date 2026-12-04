"""Unit and headless integration tests for accounts, progression, audio, and dev mob tuning."""

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from database import AudioSettings, DEVELOPER_NAME, GameDatabase, MOB_DEFINITIONS
from game import Game


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_blasphemy.db"
        self.db = GameDatabase(self.db_path)

    def tearDown(self) -> None:
        self.db.close()
        self.temp_dir.cleanup()

    def test_developer_seeded_and_no_regular_players_initially(self) -> None:
        self.assertFalse(self.db.has_non_developer_players())
        self.assertIsNone(self.db.get_active_player())

        dev = self.db.get_developer_account()
        self.assertEqual(dev.name, DEVELOPER_NAME)
        self.assertTrue(dev.is_developer)
        self.assertEqual(dev.passed_levels, (True, True, True, True, True))
        self.assertEqual(dev.max_unlocked_level, 5)
        self.assertEqual(dev.continue_level, 5)

    def test_player_creation_validation_and_rename(self) -> None:
        with self.assertRaises(ValueError):
            self.db.create_player("   ")
        with self.assertRaises(ValueError):
            self.db.create_player("developer")
        with self.assertRaises(ValueError):
            self.db.create_player("X" * 21)

        alice = self.db.create_player("Alice")
        self.assertTrue(self.db.has_non_developer_players())
        self.assertEqual(self.db.get_active_player().id, alice.id)

        with self.assertRaises(ValueError):
            self.db.create_player("alice")

        renamed = self.db.rename_player(alice.id, "Alicia")
        self.assertEqual(renamed.name, "Alicia")

        dev = self.db.get_developer_account()
        with self.assertRaises(ValueError):
            self.db.rename_player(dev.id, "Hacker")

    def test_standard_unlocked_progression(self) -> None:
        p = self.db.create_player("Pilgrim")
        self.assertEqual(p.passed_levels, (False, False, False, False, False))
        self.assertEqual(p.max_unlocked_level, 1)
        self.assertEqual(p.continue_level, 1)
        self.assertTrue(p.is_level_unlocked(1))
        self.assertFalse(p.is_level_unlocked(2))

        p = self.db.mark_level_passed(p.id, 1)
        self.assertEqual(p.passed_levels, (True, False, False, False, False))
        self.assertEqual(p.max_unlocked_level, 2)
        self.assertEqual(p.continue_level, 2)

        p = self.db.mark_level_passed(p.id, 2)
        self.assertEqual(p.passed_levels, (True, True, False, False, False))
        self.assertEqual(p.max_unlocked_level, 3)
        self.assertEqual(p.continue_level, 3)
        self.assertTrue(p.is_level_unlocked(3))
        self.assertFalse(p.is_level_unlocked(4))

        for lvl in (3, 4, 5):
            p = self.db.mark_level_passed(p.id, lvl)
        self.assertEqual(p.passed_levels, (True, True, True, True, True))
        self.assertEqual(p.max_unlocked_level, 5)
        self.assertEqual(p.continue_level, 5)

    def test_global_audio_settings_and_mob_overrides(self) -> None:
        self.db.save_audio_settings(
            AudioSettings(
                music_volume=0.25,
                sfx_volume=0.80,
                music_muted=True,
                sfx_muted=False,
            )
        )
        loaded = self.db.get_audio_settings()
        self.assertAlmostEqual(loaded.music_volume, 0.25)
        self.assertAlmostEqual(loaded.sfx_volume, 0.80)
        self.assertTrue(loaded.music_muted)
        self.assertFalse(loaded.sfx_muted)

        stats = self.db.get_mob_stats()
        self.assertEqual(len(stats), len(MOB_DEFINITIONS))

        updated = self.db.save_mob_stat("toad", health=200, attack=30, speed=290)
        self.assertEqual(updated.health, 200)
        self.assertEqual(updated.attack, 30)
        self.assertEqual(updated.speed, 290)
        self.assertAlmostEqual(updated.attack_multiplier, 2.0)
        self.assertAlmostEqual(updated.speed_multiplier, 2.0)

        reset = self.db.reset_mob_stats()
        self.assertEqual(reset["toad"].health, reset["toad"].default_health)


class GameMenuAndOverrideTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "game_test.db"
        self.game = Game(db_path=self.db_path)

    def tearDown(self) -> None:
        self.game.db.close()
        pygame.quit()
        self.temp_dir.cleanup()

    def test_prompts_create_player_when_empty_and_switches_to_dev(self) -> None:
        self.assertEqual(self.game.menu_ui.modal, "create_player")
        self.assertTrue(self.game.menu_ui.create_required)

        for ch in "Penitent":
            event = pygame.event.Event(
                pygame.KEYDOWN, key=ord(ch.lower()), unicode=ch
            )
            self.game.menu_ui.handle_event(event)
        self.game.menu_ui.handle_event(
            pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, unicode="\r")
        )

        self.assertIsNone(self.game.menu_ui.modal)
        self.assertIsNotNone(self.game.menu_ui.active_player)
        self.assertEqual(self.game.menu_ui.active_player.name, "Penitent")

        # Save dev mob override and verify it does NOT apply to normal player
        self.game.db.save_mob_stat("toad", health=500, attack=50, speed=400)
        self.game.db.save_mob_stat("king_slime", health=999, attack=45, speed=600)

        self.game._start_game(1)
        toad = next(e for e in self.game.enemies if getattr(e, "mob_key", "") == "toad")
        self.assertNotEqual(toad.max_health, 500)
        self.assertNotEqual(self.game.boss.max_health, 999)

        # Switch to Developer account and verify overrides apply to enemies & bosses
        dev = self.game.db.get_developer_account()
        self.game.db.set_active_player(dev.id)
        self.game._return_to_menu()
        self.assertTrue(self.game.menu_ui.active_player.is_developer)

        self.game._start_game(1)
        dev_toad = next(
            e for e in self.game.enemies if getattr(e, "mob_key", "") == "toad"
        )
        self.assertEqual(dev_toad.max_health, 500)
        self.assertEqual(dev_toad.damage, 50)
        self.assertEqual(self.game.boss.max_health, 999)
        self.assertEqual(self.game.boss.damage, 45)

        # Verify Level 3 boss & Level 5 final boss also receive overrides
        self.game.db.save_mob_stat("giant_frog", health=888, attack=14, speed=500)
        self.game.db.save_mob_stat("final_boss", health=1200, attack=22, speed=150)
        self.game._start_game(3)
        self.assertEqual(self.game.boss.max_health, 888)
        self.game._start_game(5)
        self.assertEqual(self.game.boss.max_health, 1200)

    def test_settings_dev_editor_and_level_completion(self) -> None:
        p = self.game.db.create_player("Knight")
        self.game.menu_ui.refresh_active_player()

        # Adjust global audio via Settings UI
        self.game.menu_ui.open_settings()
        rects = self.game.menu_ui._settings_rects()
        self.game.menu_ui.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=rects["music_plus"].center
            )
        )
        self.game.menu_ui.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=rects["sfx_mute"].center
            )
        )
        saved_audio = self.game.db.get_audio_settings()
        self.assertTrue(saved_audio.sfx_muted)
        self.assertGreater(saved_audio.music_volume, 0.45)

        # Record passing Level 1 & 2 -> unlocks Level 3
        self.game._record_level_passed(1)
        self.game._record_level_passed(2)
        self.assertEqual(self.game.menu_ui.active_player.continue_level, 3)
        self.assertTrue(self.game.menu_ui.active_player.is_level_unlocked(3))
        self.assertFalse(self.game.menu_ui.active_player.is_level_unlocked(4))

        # Switch to Developer, edit a mob stat in Dev Mob UI, verify Level 2/4 load
        dev = self.game.db.get_developer_account()
        self.game.db.set_active_player(dev.id)
        self.game.menu_ui.refresh_active_player()
        self.game.menu_ui.open_dev_mobs()
        _, rows, controls = self.game.menu_ui._dev_mobs_layout()
        first_row = rows[0]
        self.game.menu_ui.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN,
                button=1,
                pos=first_row["cells"]["health"]["plus"].center,
            )
        )
        self.assertEqual(
            self.game.db.get_mob_stats()[first_row["definition"].key].health,
            first_row["definition"].default_health + 5,
        )
        self.game.menu_ui.handle_event(
            pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=controls["reset"].center
            )
        )
        self.assertEqual(
            self.game.db.get_mob_stats()[first_row["definition"].key].health,
            first_row["definition"].default_health,
        )

        # Smoke-check Levels 2 and 4 with Developer overrides
        self.game.db.save_mob_stat("zombie", health=321, attack=12, speed=200)
        self.game.db.save_mob_stat("skeleton", health=432, attack=15, speed=220)
        self.game._start_game(2)
        zombie = next(
            e for e in self.game.enemies if getattr(e, "mob_key", "") == "zombie"
        )
        self.assertEqual(zombie.max_health, 321)
        self.game._start_game(4)
        skeleton = next(
            e for e in self.game.enemies if getattr(e, "mob_key", "") == "skeleton"
        )
        self.assertEqual(skeleton.max_health, 432)

    def test_menu_draw_smoke_across_all_modals(self) -> None:
        self.game.db.create_player("Tester")
        self.game.menu_ui.refresh_active_player()
        for modal in (None, "account_switcher", "level_select", "settings"):
            self.game.menu_ui.modal = modal
            self.game._draw()

        dev = self.game.db.get_developer_account()
        self.game.db.set_active_player(dev.id)
        self.game.menu_ui.refresh_active_player()
        self.game.menu_ui.open_settings()
        self.game._draw()
        self.game.menu_ui.open_dev_mobs()
        self.game._draw()


if __name__ == "__main__":
    unittest.main()
