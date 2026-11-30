"""Shared configuration for the movement and animation prototype."""

TITLE = "Blasphemy - Player Animation Prototype"
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60

# Colors
BACKGROUND_COLOR = (17, 19, 28)
PLATFORM_COLOR = (74, 82, 104)
PLATFORM_TOP_COLOR = (125, 137, 166)
TEXT_COLOR = (235, 238, 245)
DEBUG_BACKGROUND_COLOR = (8, 10, 16, 190)
HITBOX_COLOR = (74, 214, 122)

# Player collision box and sprite rendering
PLAYER_WIDTH = 42
PLAYER_HEIGHT = 72
PLAYER_SLIDE_HEIGHT = 38
PLAYER_SPRITE_SIZE = 192
# The artwork ends around source-pixel 48 on a 64px canvas. At 3x rendering,
# the 16 transparent pixels below it become a 48px alignment offset.
PLAYER_SPRITE_FOOT_OFFSET = 48

# Player movement (pixels and seconds)
WALK_SPEED = 260.0
SPRINT_SPEED = 430.0
JUMP_SPEED = 760.0
GRAVITY = 2100.0
MAX_FALL_SPEED = 1100.0

# Slide tuning
SLIDE_SPEED = 520.0
SLIDE_DURATION = 0.50
SLIDE_COOLDOWN = 0.30

