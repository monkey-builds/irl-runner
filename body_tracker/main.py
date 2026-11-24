"""
Body tracker for the irl-runner.

Reads the webcam and then finds your body with MediaPipe, then translates it into the game input:
  lane  - 0 (left), 1 (middle), 2 (right), based on where your hips are (HIPS DONT LIE BAAABYYYY)
  jump  - True while your hips are above your standing height
  duck  - True while your shoulders are below your standing height

Sends that to the game around 30 times a second as JSON over UDP (localhost:4242).

Run:    python tracker.py            (optional: python tracker.py 1  to use camera 1)
Self-check: python tracker.py --test
Keys in the window:  C = recalibrate,  Q = quit
"""
import csv
import json
import socket
import sys
import time
import urllib.request
from pathlib import Path
from statistics import median

# tuning variables (tweak these depending on size of your room and how far away your camera is)
JUMP_THRESHOLD = 0.06      # minimum hip rise (fraction of frame height) to count as a jump
                           # (from the log: standing wobble reached 0.035, real jumps 0.16-0.44)
                           # (hips only: when the camera is close your shoulders leave the frame mid-jump)
NOISE_MARGIN = 2.0         # a jump must also beat your standing-still wobble (measured while calibrating) by this much
DROPOUT_FRAMES = 10        # if tracking drops for up to this many frames (~0.3s, e.g. blurry mid-jump), keep the last state
LANDING_GRACE = 12         # frames after a jump where duck is ignored (your knees bend when you land)
STAND_UP_GRACE = 12        # frames after a duck where jump is ignored (standing up fools the hip tracking)
JUMP_HOLD = 3              # keep jump on this many extra frames so a one-frame glitch can't split one jump into two
DETECT_CONFIDENCE = 0.3    # how sure MediaPipe must be it sees a person (its default 0.5 drops blurry frames)
LOG_FILE = "tracker_log.csv"   # every frame gets logged here for debugging (None = off)
DUCK_THRESHOLD = 0.5       # shoulders must drop this many torso lengths to count as a duck
                           # (from the log: the dip before a jump reached 0.40, real ducks 0.77-1.03)
LANE_MARGIN = 0.04         # how far past a lane line you must move before switching (stops flicker)
SMOOTHING = 0.5            # 0 = frozen, 1 = raw/jittery
CALIBRATION_FRAMES = 60    # ~2 seconds of standing still
STILL_TOLERANCE = 0.1      # while calibrating, moving more than this many torso lengths restarts the count
CAMERA_UPSIDE_DOWN = False  # i had a stupid broken camera so i had to use this
CAMERA_SIZE = (1920, 1080) # resolution to ask the webcam for (1440p was too slow, the window still fills a 1440p screen)
EXPOSURE = -7              # shutter speed: lower = less motion blur when jumping but darker picture
                           # (auto picked ~-5 in a dim room, each step down halves blur; None = auto)
BRIGHTEN = 2.0             # digital brightness boost to make up for the faster shutter (1.0 = off)
START_FULLSCREEN = True    # open straight into fullscreen for recording (F toggles it)
DETECT_WIDTH = 960         # MediaPipe gets a shrunk copy this wide: same accuracy, much less lag
GAME_ADDRESS = ("127.0.0.1", 4242)

MODEL = "full"             # "lite" = fastest/jittery, "full" = balanced, "heavy" = steadiest/slowest
MODEL_PATH = Path(__file__).with_name(f"pose_landmarker_{MODEL}.task")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             f"pose_landmarker_{MODEL}/float16/latest/pose_landmarker_{MODEL}.task")

# MediaPipe landmark numbers
L_SHOULDER, R_SHOULDER, L_HIP, R_HIP = 11, 12, 23, 24
LANE_LINES = (1 / 3, 2 / 3)


class Controls:
    """Turns body positions (0..1 screen coordinates, y pointing down) into lane/jump/duck."""

    def __init__(self):
        self.lane = 1
        self.smooth = None          # smoothed (hip_x, hip_y, shoulder_y)
        self.samples = []           # calibration samples
        self.base_hip_y = None
        self.base_shoulder_y = None
        self.torso = None
        self.jump_amount = 0.0      # live values, shown on screen for tuning
        self.duck_amount = 0.0
        self.jump_needed = JUMP_THRESHOLD
        self.frames_since_jump = LANDING_GRACE + 1
        self.frames_since_duck = STAND_UP_GRACE + 1

    def recalibrate(self):
        self.samples = []
        self.base_hip_y = None

    def calibrated(self):
        return self.base_hip_y is not None

    def update(self, hip_x, hip_y, shoulder_y):
        # Smooth out jitter
        if self.smooth is None:
            self.smooth = (hip_x, hip_y, shoulder_y)
        a = SMOOTHING
        self.smooth = tuple(a * new + (1 - a) * old
                            for new, old in zip((hip_x, hip_y, shoulder_y), self.smooth))
        hip_x, hip_y, shoulder_y = self.smooth

        # Calibration: learns your standing height and torso size
        if not self.calibrated():
            # Only count frames where you're standing still, otherwise walking back from the keyboard gets recorded as your standing height
            torso_now = hip_y - shoulder_y
            if self.samples and abs(hip_y - self.samples[0][0]) > STILL_TOLERANCE * torso_now:
                self.samples = []
            self.samples.append((hip_y, shoulder_y))
            if len(self.samples) >= CALIBRATION_FRAMES:
                self.base_hip_y = median(s[0] for s in self.samples)
                self.base_shoulder_y = median(s[1] for s in self.samples)
                self.torso = self.base_hip_y - self.base_shoulder_y
                # How much your hips wobble in the tracking while you stand still: jumps must clearly beat it
                wobble = max(abs(s[0] - self.base_hip_y) for s in self.samples)
                self.jump_needed = max(JUMP_THRESHOLD, NOISE_MARGIN * wobble)

        self.lane = self._pick_lane(hip_x)

        jump = duck = False
        if self.calibrated():
            self.jump_amount = self.base_hip_y - hip_y
            self.duck_amount = (shoulder_y - self.base_shoulder_y) / self.torso
            # Standing up from a duck fools the hip tracking, so ignore jump right after a duck
            rising = self.jump_amount > self.jump_needed and self.frames_since_duck > STAND_UP_GRACE
            self.frames_since_jump = 0 if rising else self.frames_since_jump + 1
            jump = self.frames_since_jump <= JUMP_HOLD
            # Landing bends your knees, which looks like a duck, so ignore duck right after a jump
            duck = self.duck_amount > DUCK_THRESHOLD and self.frames_since_jump > LANDING_GRACE
            self.frames_since_duck = 0 if duck else self.frames_since_duck + 1
        return {"tracked": True, "lane": self.lane, "jump": jump, "duck": duck}

    def _pick_lane(self, x):
        target = sum(x > line for line in LANE_LINES)   # 0, 1 or 2
        if target > self.lane and x > LANE_LINES[target - 1] + LANE_MARGIN:
            return target
        if target < self.lane and x < LANE_LINES[target] - LANE_MARGIN:
            return target
        return self.lane


def run(camera_index=0):
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    if not MODEL_PATH.exists():
        print("Downloading pose model...")
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

    landmarker = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=vision.RunningMode.VIDEO,
        min_pose_detection_confidence=DETECT_CONFIDENCE,
        min_pose_presence_confidence=DETECT_CONFIDENCE,
        min_tracking_confidence=DETECT_CONFIDENCE))
    cam = cv2.VideoCapture(camera_index)   # default backend: DirectShow (CAP_DSHOW) capped this webcam at 5fps
    cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # needed for high res at full fps
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_SIZE[0])
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_SIZE[1])
    if EXPOSURE is not None:
        cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)   # 0.25 = manual exposure on most Windows webcams
        cam.set(cv2.CAP_PROP_EXPOSURE, EXPOSURE)
    print(f"Camera running at {int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
          f"{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))} @ {cam.get(cv2.CAP_PROP_FPS):.0f}fps")

    window = "Tracker  (C = recalibrate, F = fullscreen, Q = quit)"
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)   # resizable instead of fixed tiny size
    cv2.resizeWindow(window, 1280, 720)
    if START_FULLSCREEN:   # stretches the 1080p picture to fill your whole screen
        cv2.setWindowProperty(window, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    controls = Controls()
    start = time.monotonic()
    lost_frames = 0
    state = {"tracked": False, "lane": 1, "jump": False, "duck": False}
    log = None
    if LOG_FILE:
        log = csv.writer(open(Path(__file__).with_name(LOG_FILE), "w", newline="", buffering=1))  # line-buffered so a crash keeps the log
        log.writerow(["t", "detected", "tracked", "hip_x", "hip_y", "shoulder_y",
                      "jump_amount", "jump_needed", "duck_amount", "lane", "jump", "duck"])

    while True:
        ok, frame = cam.read()
        if not ok:
            print("Can't read the webcam. Try another camera index: python tracker.py 1")
            break
        if CAMERA_UPSIDE_DOWN:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        frame = cv2.flip(frame, 1)   # mirror, so moving left moves you left on screen
        if BRIGHTEN != 1.0:
            frame = cv2.convertScaleAbs(frame, alpha=BRIGHTEN)
        h, w = frame.shape[:2]
        s = h / 720   # scale for the overlay so dots and text look the same at any resolution

        small = cv2.resize(frame, (DETECT_WIDTH, int(DETECT_WIDTH * h / w)))
        image = mp.Image(image_format=mp.ImageFormat.SRGB,
                         data=cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        result = landmarker.detect_for_video(image, int((time.monotonic() - start) * 1000))

        detected = bool(result.pose_landmarks)
        if detected:
            lost_frames = 0
            p = result.pose_landmarks[0]
            hip_x = (p[L_HIP].x + p[R_HIP].x) / 2
            hip_y = (p[L_HIP].y + p[R_HIP].y) / 2
            shoulder_y = (p[L_SHOULDER].y + p[R_SHOULDER].y) / 2
            state = controls.update(hip_x, hip_y, shoulder_y)
            # Only draw the points the game actually uses
            for i in (L_SHOULDER, R_SHOULDER, L_HIP, R_HIP):
                cv2.circle(frame, (int(p[i].x * w), int(p[i].y * h)), int(6 * s), (0, 255, 255), -1)
            cx, cy, _ = controls.smooth   # smoothed hip center = what picks your lane
            cv2.circle(frame, (int(cx * w), int(cy * h)), int(12 * s), (0, 0, 255), -1)
        else:
            lost_frames += 1
            if lost_frames > DROPOUT_FRAMES:   # short dropouts keep the last state, long ones mean you left
                state = {"tracked": False, "lane": controls.lane, "jump": False, "duck": False}

        sock.sendto(json.dumps(state).encode(), GAME_ADDRESS)
        if log:
            sm = controls.smooth or (0, 0, 0)
            log.writerow([f"{time.monotonic() - start:.3f}", int(detected), int(state["tracked"]),
                          f"{sm[0]:.4f}", f"{sm[1]:.4f}", f"{sm[2]:.4f}",
                          f"{controls.jump_amount:.4f}", f"{controls.jump_needed:.4f}",
                          f"{controls.duck_amount:.3f}", state["lane"], int(state["jump"]), int(state["duck"])])

        # Debug overlay
        for line in LANE_LINES:
            cv2.line(frame, (int(line * w), 0), (int(line * w), h), (255, 255, 255), int(2 * s))
        if not state["tracked"]:
            status = "NO PERSON IN FRAME"
        elif not controls.calibrated():
            status = f"STAND STILL - calibrating {len(controls.samples)}/{CALIBRATION_FRAMES}"
        else:
            status = (f"LANE {state['lane']}"
                      + ("  JUMP" if state["jump"] else "")
                      + ("  DUCK" if state["duck"] else ""))
        cv2.putText(frame, status, (int(20 * s), int(50 * s)), cv2.FONT_HERSHEY_SIMPLEX,
                    1.2 * s, (0, 255, 0), int(3 * s))
        if controls.calibrated():   # live numbers for tuning the thresholds
            tuning = (f"jump {controls.jump_amount:.3f} / {controls.jump_needed:.3f}    "
                      f"duck {controls.duck_amount:.2f} / {DUCK_THRESHOLD}")
            cv2.putText(frame, tuning, (int(20 * s), int(90 * s)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8 * s, (255, 255, 255), int(2 * s))
        cv2.imshow(window, frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("f"):
            fullscreen = cv2.getWindowProperty(window, cv2.WND_PROP_FULLSCREEN) == cv2.WINDOW_FULLSCREEN
            cv2.setWindowProperty(window, cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_NORMAL if fullscreen else cv2.WINDOW_FULLSCREEN)
        if key == ord("c"):
            controls.recalibrate()

    cam.release()
    cv2.destroyAllWindows()

# just an easy way of testing calibration
def self_test():
    c = Controls()
    for _ in range(30):                              # walking back from the keyboard
        out = c.update(0.5, 0.8, 0.4)
    assert not c.calibrated()
    for _ in range(CALIBRATION_FRAMES + 10):         # then stand still in the middle
        out = c.update(0.5, 0.6, 0.3)
    assert c.calibrated() and out == {"tracked": True, "lane": 1, "jump": False, "duck": False}

    for _ in range(10):                              # jump: hips rise
        out = c.update(0.5, 0.45, 0.15)
    assert out["jump"] and not out["duck"]

    for _ in range(LANDING_GRACE):                   # landing: knees bend, but no duck right after a jump
        out = c.update(0.5, 0.65, 0.5)
        assert not out["duck"]
    for _ in range(5):                               # still crouched after the grace period: real duck
        out = c.update(0.5, 0.65, 0.5)
    assert out["duck"] and not out["jump"]

    for _ in range(10):                              # standing up fools the hips into looking high: not a jump
        out = c.update(0.5, 0.52, 0.3)
        assert not out["jump"]
    for _ in range(10):                              # back to standing
        out = c.update(0.5, 0.6, 0.3)
    assert not out["jump"] and not out["duck"]

    jumps = 0                                        # one glitchy frame mid-jump must not make two jumps
    for hip in [0.45] * 5 + [0.6] + [0.45] * 5 + [0.6] * 15:
        was = out["jump"]
        out = c.update(0.5, hip, 0.15 if hip < 0.6 else 0.3)
        jumps += out["jump"] and not was
    assert jumps == 1

    for _ in range(10):                              # just past the line: no flicker
        out = c.update(0.35, 0.6, 0.3)
    assert out["lane"] == 1
    for _ in range(10):                              # clearly left
        out = c.update(0.2, 0.6, 0.3)
    assert out["lane"] == 0
    for _ in range(10):                              # straight to the right
        out = c.update(0.85, 0.6, 0.3)
    assert out["lane"] == 2
    # Wobbly tracking while standing: calibration learns the wobble, so it never counts as a jump
    c = Controls()
    for i in range(CALIBRATION_FRAMES + 20):
        out = c.update(0.5, 0.6 + (0.1 if i % 2 else -0.1), -0.1)
    assert c.calibrated() and c.jump_needed > JUMP_THRESHOLD
    for i in range(30):
        out = c.update(0.5, 0.6 + (0.1 if i % 2 else -0.1), -0.1)
        assert not out["jump"]
    for _ in range(10):                              # a real jump still counts
        out = c.update(0.5, 0.45, -0.25)
    assert out["jump"]
    print("self-test passed")


if __name__ == "__main__":
    if "--test" in sys.argv:
        self_test()
    else:
        run(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
