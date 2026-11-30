# Blasphemy

Blasphemy is a horizontally progressing hack-and-slash game built with Python and Pygame.

## Phase 1

The `phase-1` branch contains the first playable movement prototype:

- Walk left and right
- Sprint
- Jump, fall, and land
- Platform, wall, floor, and ceiling collision
- Player movement states
- A temporary test arena and debug panel

The player and environment deliberately use placeholder graphics. Finished sprites, sliding, attacks, enemies, and camera scrolling belong to later development phases.

## Requirements

- Python 3.10 or newer
- Pygame 2.6.1

## Setup

Create and activate a virtual environment, then install the dependency:

```bash
python -m venv .venv
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS or Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Start the prototype:

```bash
python main.py
```

## Controls

| Action | Key |
| --- | --- |
| Move left | `A` or Left Arrow |
| Move right | `D` or Right Arrow |
| Sprint | Hold Left or Right Shift while moving |
| Jump | Space |
| Quit | Escape |

