"""Melee combat hit detection and damage application."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import pygame

from player import Player
from settings import ATTACK_DAMAGE


class DamageTarget(Protocol):
    active: bool
    rect: pygame.Rect

    def take_damage(self, amount: int, attack_id: int, strike_direction: int) -> bool:
        ...


@dataclass(frozen=True)
class DamageHit:
    """A confirmed hit with enough information to drive visual feedback."""

    target: DamageTarget
    amount: int
    position: pygame.Vector2


def resolve_player_melee_attack(
    player: Player,
    targets: Sequence[DamageTarget],
    damage: int | None = None,
) -> list[DamageHit]:
    """Hit active targets overlapping the player's active strike frame at most once."""
    hitbox = player.active_attack_hitbox
    if hitbox is None:
        return []

    applied_damage = player.current_attack_damage if damage is None else damage
    hits: list[DamageHit] = []
    for target in targets:
        if target.active and hitbox.colliderect(target.rect):
            if target.take_damage(applied_damage, player.attack_id, player.facing):
                confirmed_damage = getattr(
                    target, "last_damage_taken", applied_damage
                )
                hits.append(
                    DamageHit(
                        target=target,
                        amount=confirmed_damage,
                        position=pygame.Vector2(target.rect.centerx, target.rect.top),
                    )
                )
    return hits

