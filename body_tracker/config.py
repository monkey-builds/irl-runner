"""Every setting for the tracker in one place: tweak these for your room, camera and screen."""

# Jump: hips only, because when the camera is close your shoulders leave the frame mid-jump
JUMP_THRESHOLD = 0.08      # minimum hip rise (fraction of frame height) to count as a jump
                           # (from the log: standing wobble reached 0.035, real jumps 0.08-0.21)
NOISE_MARGIN = 2.0         # a jump must also beat your standing-still wobble (measured while calibrating) by this much
JUMP_HOLD = 3              # keep jump on this many extra frames so a one-frame glitch can't split one jump into two
LANDING_GRACE = 12         # frames after a jump where duck is ignored (your knees bend when you land)

# Duck
DUCK_THRESHOLD = 0.5       # shoulders must drop this many torso lengths to count as a duck
                           # (from the log: the dip before a jump reached 0.40, real ducks 0.77-1.03)
STAND_UP_GRACE = 12        # frames after a duck where jump is ignored (standing up fools the hip tracking)

# Lanes
LANE_LINES = (1 / 3, 2 / 3)  # where the lanes split, as a fraction of frame width
LANE_MARGIN = 0.04         # how far past a lane line you must move before switching (stops flicker)

# Tracking
SMOOTHING = 0.5            # 0 = frozen, 1 = raw/jittery
CALIBRATION_FRAMES = 60    # ~2 seconds of standing still
STILL_TOLERANCE = 0.1      # while calibrating, moving more than this many torso lengths restarts the count
DROPOUT_FRAMES = 10        # if tracking drops for up to this many frames (~0.3s, e.g. blurry mid-jump), keep the last state
DETECT_CONFIDENCE = 0.3    # how sure MediaPipe must be it sees a person (its default 0.5 drops blurry frames)
DETECT_WIDTH = 960         # MediaPipe gets a shrunk copy this wide: same accuracy, much less lag
MODEL = "heavy"            # "lite" = fastest/jittery, "full" = balanced, "heavy" = steadiest/slowest

# Camera
CAMERA_SIZE = (1920, 1080)  # resolution to ask the webcam for (1440p was too slow)
EXPOSURE = -7              # shutter speed: lower = less motion blur when jumping but darker picture
                           # (auto picked ~-5 in a dim room, each step down halves blur; None = auto)
BRIGHTEN = 2.0             # digital brightness boost to make up for the faster shutter (1.0 = off)
CAMERA_UPSIDE_DOWN = False  # i had a stupid broken camera so i had to use this

# Window
WINDOW_SCALE = 0.25        # camera window width as a fraction of the screen, parked in the bottom-right corner
START_FULLSCREEN = False   # open straight into fullscreen instead (F toggles it)

# Output
GAME_ADDRESS = ("127.0.0.1", 4242)
LOG_FILE = "tracker_log.csv"  # every frame gets logged here for debugging (None = off)
