"""Shared new dungeon background used by Level 3."""

from dungeon_world import DungeonBackground


class OssuaryBackground(DungeonBackground):
    def __init__(self) -> None:
        super().__init__(seed=3303, wall_tint=(205, 213, 216))
