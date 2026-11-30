# Blasphemy

Blasphemy is a horizontally progressing hack-and-slash game built with Python and Pygame.

## Current prototype

The `phase-1` branch currently contains:

- Walk and sprint animations
- A shared jump-and-fall animation
- Ground-only sliding with a short cooldown
- Automatic sprite inversion when facing left
- Variable animation frame counts loaded from numbered PNG files
- A collision box independent of the 64x64 artwork
- Platform, wall, floor, and ceiling collision
- A temporary test arena and animation debug panel

Attack and death frames are loaded and validated, but their gameplay states will be connected during the combat phase.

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

## Controls

| Action | Key |
| --- | --- |
| Move left | `A` or Left Arrow |
| Move right | `D` or Right Arrow |
| Sprint | Hold Left or Right Shift while moving |
| Jump | Space |
| Slide | Left or Right Ctrl |
| Quit | Escape |

