"""Melee combat hit detection and damage application."""

from collections.abc import Sequence
from typing import Protocol

import pygame

from player import Player
from settings import ATTACK_DAMAGE


class DamageTarget(Protocol):
    active: bool
    rect: pygame.Rect

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        ...


def resolve_player_melee_attack(
    player: Player,
    targets: Sequence[DamageTarget],
    damage: int = ATTACK_DAMAGE,
) -> list[DamageTarget]:
    """Hit active targets overlapping the player's active strike frame at most once."""
    hitbox = player.active_attack_hitbox
    if hitbox is None:
        return []

    hit_targets: list[DamageTarget] = []
    for target in targets:
        if target.active and hitbox.colliderect(target.rect):
            if target.take_damage(damage, player.attack_id, player.facing):
                hit_targets.append(target)
    return hit_targets
