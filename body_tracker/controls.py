"""Turns body positions into game input: lane, jump and duck."""
from statistics import median

from config import (CALIBRATION_FRAMES, DUCK_THRESHOLD, JUMP_HOLD, JUMP_THRESHOLD, LANDING_GRACE,
                    LANE_LINES, LANE_MARGIN, NOISE_MARGIN, SMOOTHING, STAND_UP_GRACE, STILL_TOLERANCE)


class Controls:
    """Body positions (0..1 screen coordinates, y pointing down) in, lane/jump/duck out."""

    def __init__(self):
        self.lane = 1
        self.smooth = None # smoothed (hip_x, hip_y, shoulder_y)
        self.samples = [] # calibration samples
        self.base_hip_y = None
        self.base_shoulder_y = None
        self.torso = None
        self.jump_amount = 0.0 # live values, shown on screen for tuning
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

        if not self.calibrated():
            self._calibrate(hip_y, shoulder_y)

        self.lane = self._pick_lane(hip_x)

        jump = duck = False
        if self.calibrated():
            self.jump_amount = self.base_hip_y - hip_y
            self.duck_amount = (shoulder_y - self.base_shoulder_y) / self.torso
            # Standing up from a duck fools the hip tracking, so ignores jump right after a duck
            rising = self.jump_amount > self.jump_needed and self.frames_since_duck > STAND_UP_GRACE
            self.frames_since_jump = 0 if rising else self.frames_since_jump + 1
            jump = self.frames_since_jump <= JUMP_HOLD
            # Landing bends your knees (unless you are a fat idiot like me who doesnt know how to land), which looks like a duck, so ignore duck right after a jump
            duck = self.duck_amount > DUCK_THRESHOLD and self.frames_since_jump > LANDING_GRACE
            self.frames_since_duck = 0 if duck else self.frames_since_duck + 1
        return {"tracked": True, "lane": self.lane, "jump": jump, "duck": duck}

    def _calibrate(self, hip_y, shoulder_y):
        """Learns your standing height and torso size."""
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

    def _pick_lane(self, x):
        target = sum(x > line for line in LANE_LINES)   # 0, 1 or 2
        if target > self.lane and x > LANE_LINES[target - 1] + LANE_MARGIN:
            return target
        if target < self.lane and x < LANE_LINES[target] - LANE_MARGIN:
            return target
        return self.lane
