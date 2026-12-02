# Blasphemy

Blasphemy is a horizontally progressing hack-and-slash game built with Python and Pygame.

## Current prototype

Phase 1 is complete. The branch now provides the player-action, animation, traversal, and Level 1 environment foundation needed for combat development.

The `phase-1` branch currently contains:

- Walk and sprint animations
- A shared jump-and-fall animation
- Ground-only sliding with a short cooldown
- One-shot basic attack animation with movement lock and cooldown
- Automatic sprite inversion when facing left
- Variable animation frame counts loaded from numbered PNG files
- A collision box independent of the 64x64 artwork
- Platform, wall, floor, and ceiling collision
- A 9,600-pixel horizontally scrolling ruined-village level
- Dead-zone camera movement with layered parallax scenery
- Slowly drifting clouds and a restrained ambient ash layer
- Non-collidable stones and plants arranged across foreground and midground depth
- Limited, smoothed vertical camera movement and vertical parallax
- Grass-topped ground foundations
- Single, medium, and large floating-platform artwork with separate collisions
- Uniform floating-platform thickness with airborne single stepping stones
- One-way floating platforms that can be jumped through from below
- Depth-aware platform rendering that hides the warrior behind platforms while rising
- `ground.png` scenery with grass foreground overlap around the warrior's feet
- Three checkpoints and pit respawning, with distinct angelic relic markers
- Distance-based falling damage and a player health bar
- A dungeon-entrance endpoint for Level 1
- A summonable training dummy with hit reactions
- Floating damage numbers for confirmed melee hits
- Toad enemies with patrol, pursuit, melee, hurt, death, and respawn behavior
- Red and blue Slimes with hopping movement and impact attacks
- Player hit knockback and brief post-hit invulnerability

The basic attack deals 25 damage to the training dummy and enemies. Toads take three hits and Slimes take two. Defeated enemies return after 30 seconds, while player death immediately resets every enemy encounter. Attack and hurt areas remain visible in debug mode.

The route is structured for an eventual playtime of roughly three minutes once enemy encounters are added. Traversal is intentionally faster while the level contains no enemies.

Falling 240 pixels or more causes tiered landing damage. Falling below the level deducts 30 health and returns the warrior to the latest checkpoint. If health reaches zero, the checkpoint respawn restores it.

## Requirements

- Python 3.10 through 3.13
- Pygame 2.6.1

Install Pygame:

```powershell
py -3.13 -m pip install --only-binary=:all: pygame==2.6.1
```

Run the prototype:

```powershell
py -3.13 main.py
```

The app opens on a level-selection screen:

- **Level 1 — Ruined Village** is fully playable with its enemy encounters and King Slime.
- **Level 2 — Forgotten Crypt** adds Zombies, directional Beasts and Flames, ambushing Cultists, and a Giant Frog boss guarding the crypt exit.
- **Level 3 — Bone Ossuary** is an enemy-free terrain preview built around platforming, pits, bone alcoves, pillars, and skull-lined halls.
- **Level 4 — Heretic Cathedral** is an enemy-free vertical route through dark arches, red windows, banners, pillars, and candelabra-lit halls.
- Level 5 is visible but remains locked.

## Controls

| Action | Key |
| --- | --- |
| Move left | `A` or Left Arrow |
| Move right | `D` or Right Arrow |
| Sprint | Hold Left or Right Shift while moving |
| Jump | Space |
| Slide | Left or Right Ctrl |
| Basic attack | `J` or Left Mouse Button |
| Toggle training dummy | `C` |
| Toggle debug panel and attack area | `F3` |
| Quit | Escape |



