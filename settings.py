"""Shared configuration for the movement and animation prototype."""

TITLE = "Blasphemy - Ruined Village"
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

# Level and camera
LEVEL_WIDTH = 9600
GROUND_Y = 650
PIT_DEATH_Y = 930
CAMERA_LEFT_BOUNDARY = 390
CAMERA_RIGHT_BOUNDARY = 780
CAMERA_UPPER_TRIGGER = 560
CAMERA_LOWER_TRIGGER = 640
CAMERA_MIN_Y = -110
CAMERA_MAX_Y = 180
CAMERA_VERTICAL_SMOOTHING = 7.0
PLATFORM_FILL_COLOR = (0, 0, 0)
PLATFORM_EDGE_COLOR = (63, 73, 73)
CHECKPOINT_COLOR = (212, 155, 69)
EXIT_COLOR = (184, 198, 186)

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
SLIDE_DURATION = 0.30
SLIDE_COOLDOWN = 0.10

# Basic attack prototype
ATTACK_COOLDOWN = 0.01
ATTACK_RANGE = 92
ATTACK_HEIGHT = 54
ATTACK_BODY_OVERLAP = 8
ATTACK_ACTIVE_FRAME_INDEX = 3  # 0-based index -> 4th frame (attack_4.png)
ATTACK_DAMAGE = 25

# Training dummy hurtbox, spawning, and sprite rendering
DUMMY_WIDTH = 48
DUMMY_HEIGHT = 70
DUMMY_SPRITE_SIZE = 96
# The artwork ends 4 source pixels above the bottom of the 32px canvas.
# At 96px rendering (3x), those 4 transparent pixels become a 12px offset.
DUMMY_SPRITE_FOOT_OFFSET = round(4 * DUMMY_SPRITE_SIZE / 32)
DUMMY_SPAWN_OFFSET = 90

# Health and falling
MAX_HEALTH = 100
PIT_DAMAGE = 30
FALL_DAMAGE_TIERS = ((240, 10), (400, 25), (600, 45))

# Audio
LEVEL_1_MUSIC_PATH = "soundtrack/level_1/Through_The_Iron_Bough.mp3"
SWORD_SLASH_SFX_PATH = "soundtrack/slash-sword.mp3"
MUSIC_VOLUME = 0.45
SFX_VOLUME = 0.75

