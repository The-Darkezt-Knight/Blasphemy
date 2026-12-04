"""SQLite persistence for player accounts, progression, global audio, and dev mob tuning."""

from dataclasses import dataclass
from pathlib import Path
import sqlite3

from settings import (
    CULTIST_DAMAGE,
    CULTIST_MAX_HEALTH,
    CULTIST_PROJECTILE_SPEED,
    FINAL_BOSS_MAX_HEALTH,
    FINAL_BOSS_TENTACLE_DAMAGE,
    FLYING_EYE_DAMAGE,
    FLYING_EYE_DASH_SPEED,
    FLYING_EYE_MAX_HEALTH,
    GIANT_FROG_MAX_HEALTH,
    GIANT_FROG_MAX_LEAP_SPEED_X,
    GIANT_FROG_SLAM_DAMAGE,
    GOBLIN_CHASE_SPEED,
    GOBLIN_DAMAGE,
    GOBLIN_MAX_HEALTH,
    KING_SLIME_DAMAGE,
    KING_SLIME_MAX_HEALTH,
    KING_SLIME_MAX_LEAP_SPEED_X,
    MUSHROOM_CHARGE_SPEED,
    MUSHROOM_DAMAGE,
    MUSHROOM_MAX_HEALTH,
    MUSIC_VOLUME,
    SFX_VOLUME,
    SKELETON_CHASE_SPEED,
    SKELETON_DAMAGE,
    SKELETON_MAX_HEALTH,
    SLIME_CHASE_JUMP_SPEED,
    SLIME_DAMAGE,
    SLIME_MAX_HEALTH,
    TOAD_CHASE_SPEED,
    TOAD_DAMAGE,
    TOAD_MAX_HEALTH,
    ZOMBIE_CHASE_SPEED,
    ZOMBIE_DAMAGE,
    ZOMBIE_MAX_HEALTH,
)

DEVELOPER_NAME = "Developer"
MAX_PLAYER_NAME_LENGTH = 20
DEFAULT_DB_PATH = Path("blasphemy.db")


@dataclass(frozen=True)
class MobDefinition:
    """Metadata and baseline stats for an editable mob or boss."""

    key: str
    display_name: str
    default_health: int
    default_attack: int
    default_speed: int


@dataclass(frozen=True)
class MobStats:
    """Effective health, attack, and speed for a mob."""

    key: str
    display_name: str
    health: int
    attack: int
    speed: int
    default_health: int
    default_attack: int
    default_speed: int

    @property
    def attack_multiplier(self) -> float:
        return self.attack / max(1, self.default_attack)

    @property
    def speed_multiplier(self) -> float:
        return self.speed / max(1, self.default_speed)


MOB_DEFINITIONS: tuple[MobDefinition, ...] = (
    MobDefinition("toad", "Toad", TOAD_MAX_HEALTH, TOAD_DAMAGE, round(TOAD_CHASE_SPEED)),
    MobDefinition("slime", "Slime", SLIME_MAX_HEALTH, SLIME_DAMAGE, round(SLIME_CHASE_JUMP_SPEED)),
    MobDefinition("zombie", "Zombie", ZOMBIE_MAX_HEALTH, ZOMBIE_DAMAGE, round(ZOMBIE_CHASE_SPEED)),
    MobDefinition("cultist", "Cultist", CULTIST_MAX_HEALTH, CULTIST_DAMAGE, round(CULTIST_PROJECTILE_SPEED)),
    MobDefinition("mushroom", "Mushroom", MUSHROOM_MAX_HEALTH, MUSHROOM_DAMAGE, round(MUSHROOM_CHARGE_SPEED)),
    MobDefinition("flying_eye", "Flying Eye", FLYING_EYE_MAX_HEALTH, FLYING_EYE_DAMAGE, round(FLYING_EYE_DASH_SPEED)),
    MobDefinition("goblin", "Goblin", GOBLIN_MAX_HEALTH, GOBLIN_DAMAGE, round(GOBLIN_CHASE_SPEED)),
    MobDefinition("skeleton", "Skeleton", SKELETON_MAX_HEALTH, SKELETON_DAMAGE, round(SKELETON_CHASE_SPEED)),
    MobDefinition("fire_skull", "Fire Skull", 55, 11, 145),
    MobDefinition("crow", "Crow", 35, 8, 165),
    MobDefinition("dragon", "Dragon", 140, 15, 105),
    MobDefinition("hell_beast", "Hell Beast", 120, 13, 330),
    MobDefinition("king_slime", "Boss: King Slime", KING_SLIME_MAX_HEALTH, KING_SLIME_DAMAGE, round(KING_SLIME_MAX_LEAP_SPEED_X)),
    MobDefinition("giant_frog", "Boss: Mutant Toad", GIANT_FROG_MAX_HEALTH, GIANT_FROG_SLAM_DAMAGE, round(GIANT_FROG_MAX_LEAP_SPEED_X)),
    MobDefinition("final_boss", "Boss: Monstrum", FINAL_BOSS_MAX_HEALTH, FINAL_BOSS_TENTACLE_DAMAGE, 100),
)

MOB_DEFINITION_BY_KEY: dict[str, MobDefinition] = {
    definition.key: definition for definition in MOB_DEFINITIONS
}


@dataclass(frozen=True)
class PlayerAccount:
    """Stored player profile and per-level completion flags."""

    id: int
    name: str
    is_developer: bool
    level_1_passed: bool
    level_2_passed: bool
    level_3_passed: bool
    level_4_passed: bool
    level_5_passed: bool

    @property
    def passed_levels(self) -> tuple[bool, bool, bool, bool, bool]:
        return (
            self.level_1_passed,
            self.level_2_passed,
            self.level_3_passed,
            self.level_4_passed,
            self.level_5_passed,
        )

    @property
    def highest_passed_level(self) -> int:
        highest = 0
        for index, passed in enumerate(self.passed_levels, start=1):
            if passed:
                highest = index
        return highest

    @property
    def max_unlocked_level(self) -> int:
        if self.is_developer:
            return 5
        return min(5, self.highest_passed_level + 1)

    @property
    def continue_level(self) -> int:
        return self.max_unlocked_level

    def is_level_unlocked(self, level_number: int) -> bool:
        return 1 <= level_number <= self.max_unlocked_level


@dataclass(frozen=True)
class AudioSettings:
    """Global audio settings shared across all accounts."""

    music_volume: float = MUSIC_VOLUME
    sfx_volume: float = SFX_VOLUME
    music_muted: bool = False
    sfx_muted: bool = False


class GameDatabase:
    """Manages SQLite persistence for accounts, global settings, and dev mob tuning."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self.ensure_developer_account()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS players (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    is_developer INTEGER NOT NULL DEFAULT 0,
                    level_1_passed INTEGER NOT NULL DEFAULT 0,
                    level_2_passed INTEGER NOT NULL DEFAULT 0,
                    level_3_passed INTEGER NOT NULL DEFAULT 0,
                    level_4_passed INTEGER NOT NULL DEFAULT 0,
                    level_5_passed INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mob_overrides (
                    mob_key TEXT PRIMARY KEY,
                    health INTEGER NOT NULL,
                    attack INTEGER NOT NULL,
                    speed INTEGER NOT NULL
                )
                """
            )

    def ensure_developer_account(self) -> PlayerAccount:
        row = self._conn.execute(
            "SELECT * FROM players WHERE is_developer = 1 OR name = ? COLLATE NOCASE",
            (DEVELOPER_NAME,),
        ).fetchone()
        if row is None:
            with self._conn:
                cursor = self._conn.execute(
                    """
                    INSERT INTO players (
                        name, is_developer,
                        level_1_passed, level_2_passed, level_3_passed,
                        level_4_passed, level_5_passed
                    ) VALUES (?, 1, 1, 1, 1, 1, 1)
                    """,
                    (DEVELOPER_NAME,),
                )
            row = self._conn.execute(
                "SELECT * FROM players WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
        elif not row["is_developer"] or not all(
            row[f"level_{level}_passed"] for level in range(1, 6)
        ):
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE players
                    SET name = ?, is_developer = 1,
                        level_1_passed = 1, level_2_passed = 1, level_3_passed = 1,
                        level_4_passed = 1, level_5_passed = 1
                    WHERE id = ?
                    """,
                    (DEVELOPER_NAME, row["id"]),
                )
            row = self._conn.execute(
                "SELECT * FROM players WHERE id = ?", (row["id"],)
            ).fetchone()
        return self._row_to_player(row)

    @staticmethod
    def _row_to_player(row: sqlite3.Row) -> PlayerAccount:
        return PlayerAccount(
            id=int(row["id"]),
            name=str(row["name"]),
            is_developer=bool(row["is_developer"]),
            level_1_passed=bool(row["level_1_passed"]),
            level_2_passed=bool(row["level_2_passed"]),
            level_3_passed=bool(row["level_3_passed"]),
            level_4_passed=bool(row["level_4_passed"]),
            level_5_passed=bool(row["level_5_passed"]),
        )

    def _validate_player_name(
        self, raw_name: str, *, exclude_player_id: int | None = None
    ) -> str:
        name = " ".join(raw_name.strip().split())
        if not name:
            raise ValueError("Player name cannot be empty.")
        if len(name) > MAX_PLAYER_NAME_LENGTH:
            raise ValueError(
                f"Player name must be {MAX_PLAYER_NAME_LENGTH} characters or fewer."
            )
        if name.casefold() == DEVELOPER_NAME.casefold():
            raise ValueError("'Developer' is a reserved account name.")
        existing = self._conn.execute(
            "SELECT id FROM players WHERE name = ? COLLATE NOCASE", (name,)
        ).fetchone()
        if existing is not None and int(existing["id"]) != exclude_player_id:
            raise ValueError(f"An account named '{name}' already exists.")
        return name

    def has_non_developer_players(self) -> bool:
        row = self._conn.execute(
            "SELECT 1 FROM players WHERE is_developer = 0 LIMIT 1"
        ).fetchone()
        return row is not None

    def list_players(self, *, include_developer: bool = True) -> list[PlayerAccount]:
        query = (
            "SELECT * FROM players ORDER BY is_developer ASC, id ASC"
            if include_developer
            else "SELECT * FROM players WHERE is_developer = 0 ORDER BY id ASC"
        )
        rows = self._conn.execute(query).fetchall()
        return [self._row_to_player(row) for row in rows]

    def get_player(self, player_id: int) -> PlayerAccount | None:
        row = self._conn.execute(
            "SELECT * FROM players WHERE id = ?", (player_id,)
        ).fetchone()
        return self._row_to_player(row) if row is not None else None

    def get_developer_account(self) -> PlayerAccount:
        return self.ensure_developer_account()

    def get_active_player(self) -> PlayerAccount | None:
        raw_id = self._get_setting("active_player_id")
        if raw_id is not None:
            try:
                player = self.get_player(int(raw_id))
            except ValueError:
                player = None
            if player is not None:
                return player

        first_regular = self._conn.execute(
            "SELECT * FROM players WHERE is_developer = 0 ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if first_regular is None:
            return None
        player = self._row_to_player(first_regular)
        self.set_active_player(player.id)
        return player

    def set_active_player(self, player_id: int) -> PlayerAccount:
        player = self.get_player(player_id)
        if player is None:
            raise ValueError(f"Player id {player_id} does not exist.")
        self._set_setting("active_player_id", str(player.id))
        return player

    def create_player(self, raw_name: str, *, set_active: bool = True) -> PlayerAccount:
        name = self._validate_player_name(raw_name)
        with self._conn:
            cursor = self._conn.execute(
                "INSERT INTO players (name, is_developer) VALUES (?, 0)",
                (name,),
            )
            player_id = int(cursor.lastrowid)
        if set_active:
            return self.set_active_player(player_id)
        player = self.get_player(player_id)
        assert player is not None
        return player

    def rename_player(self, player_id: int, raw_name: str) -> PlayerAccount:
        player = self.get_player(player_id)
        if player is None:
            raise ValueError("Player account not found.")
        if player.is_developer:
            raise ValueError("The Developer account cannot be renamed.")
        name = self._validate_player_name(raw_name, exclude_player_id=player_id)
        with self._conn:
            self._conn.execute(
                "UPDATE players SET name = ? WHERE id = ?",
                (name, player_id),
            )
        updated = self.get_player(player_id)
        assert updated is not None
        return updated

    def mark_level_passed(self, player_id: int, level_number: int) -> PlayerAccount:
        if level_number not in {1, 2, 3, 4, 5}:
            raise ValueError(f"Invalid level number: {level_number}")
        column = f"level_{level_number}_passed"
        with self._conn:
            self._conn.execute(
                f"UPDATE players SET {column} = 1 WHERE id = ?",
                (player_id,),
            )
        updated = self.get_player(player_id)
        assert updated is not None
        return updated

    def _get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self._conn.execute(
            "SELECT value FROM app_settings WHERE key = ?", (key,)
        ).fetchone()
        return str(row["value"]) if row is not None else default

    def _set_setting(self, key: str, value: str) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO app_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )

    def get_audio_settings(self) -> AudioSettings:
        def _float_setting(key: str, default: float) -> float:
            raw = self._get_setting(key)
            if raw is None:
                return default
            try:
                return max(0.0, min(1.0, float(raw)))
            except ValueError:
                return default

        def _bool_setting(key: str, default: bool) -> bool:
            raw = self._get_setting(key)
            if raw is None:
                return default
            return raw == "1"

        return AudioSettings(
            music_volume=_float_setting("music_volume", MUSIC_VOLUME),
            sfx_volume=_float_setting("sfx_volume", SFX_VOLUME),
            music_muted=_bool_setting("music_muted", False),
            sfx_muted=_bool_setting("sfx_muted", False),
        )

    def save_audio_settings(self, settings: AudioSettings) -> None:
        with self._conn:
            pairs = (
                ("music_volume", f"{max(0.0, min(1.0, settings.music_volume)):.3f}"),
                ("sfx_volume", f"{max(0.0, min(1.0, settings.sfx_volume)):.3f}"),
                ("music_muted", "1" if settings.music_muted else "0"),
                ("sfx_muted", "1" if settings.sfx_muted else "0"),
            )
            self._conn.executemany(
                """
                INSERT INTO app_settings (key, value)
                VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                pairs,
            )

    def get_mob_stats(self) -> dict[str, MobStats]:
        rows = {
            str(row["mob_key"]): row
            for row in self._conn.execute("SELECT * FROM mob_overrides").fetchall()
        }
        result: dict[str, MobStats] = {}
        for definition in MOB_DEFINITIONS:
            override = rows.get(definition.key)
            health = (
                max(1, int(override["health"]))
                if override is not None
                else definition.default_health
            )
            attack = (
                max(1, int(override["attack"]))
                if override is not None
                else definition.default_attack
            )
            speed = (
                max(1, int(override["speed"]))
                if override is not None
                else definition.default_speed
            )
            result[definition.key] = MobStats(
                key=definition.key,
                display_name=definition.display_name,
                health=health,
                attack=attack,
                speed=speed,
                default_health=definition.default_health,
                default_attack=definition.default_attack,
                default_speed=definition.default_speed,
            )
        return result

    def save_mob_stat(
        self, mob_key: str, *, health: int, attack: int, speed: int
    ) -> MobStats:
        if mob_key not in MOB_DEFINITION_BY_KEY:
            raise ValueError(f"Unknown mob key: {mob_key}")
        clamped_health = max(1, min(9999, int(health)))
        clamped_attack = max(1, min(999, int(attack)))
        clamped_speed = max(1, min(2000, int(speed)))
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO mob_overrides (mob_key, health, attack, speed)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(mob_key) DO UPDATE SET
                    health = excluded.health,
                    attack = excluded.attack,
                    speed = excluded.speed
                """,
                (mob_key, clamped_health, clamped_attack, clamped_speed),
            )
        return self.get_mob_stats()[mob_key]

    def reset_mob_stats(self, mob_key: str | None = None) -> dict[str, MobStats]:
        with self._conn:
            if mob_key is None:
                self._conn.execute("DELETE FROM mob_overrides")
            else:
                self._conn.execute(
                    "DELETE FROM mob_overrides WHERE mob_key = ?", (mob_key,)
                )
        return self.get_mob_stats()
