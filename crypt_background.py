"""Shared new dungeon background used by Level 2."""

from dungeon_world import DungeonBackground


class CryptBackground(DungeonBackground):
    def __init__(self) -> None:
        super().__init__(seed=2202, wall_tint=(190, 202, 212))
