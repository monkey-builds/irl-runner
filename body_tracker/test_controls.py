"""Tests for the lane/jump/duck logic. Run: python test_controls.py  (pytest works too)"""
from config import CALIBRATION_FRAMES, JUMP_THRESHOLD, LANDING_GRACE
from controls import Controls


def feed(c, frames, hip_x, hip_y, shoulder_y):
    for _ in range(frames):
        out = c.update(hip_x, hip_y, shoulder_y)
    return out


def calibrated_controls():
    c = Controls()
    feed(c, CALIBRATION_FRAMES + 10, 0.5, 0.6, 0.3)
    return c


def test_calibrates_only_when_standing_still():
    c = Controls()
    feed(c, 30, 0.5, 0.8, 0.4)                              # walking back from the keyboard
    assert not c.calibrated()
    out = feed(c, CALIBRATION_FRAMES + 10, 0.5, 0.6, 0.3)   # then stand still in the middle
    assert c.calibrated() and out == {"tracked": True, "lane": 1, "jump": False, "duck": False}


def test_jump_landing_and_duck():
    c = calibrated_controls()
    out = feed(c, 10, 0.5, 0.45, 0.15)                      # jump: hips rise
    assert out["jump"] and not out["duck"]
    for _ in range(LANDING_GRACE):                          # landing: knees bend, but no duck right after a jump
        assert not c.update(0.5, 0.7, 0.6)["duck"]
    out = feed(c, 5, 0.5, 0.7, 0.6)                         # still crouched after the grace period: real duck
    assert out["duck"] and not out["jump"]
    for _ in range(10):                                     # standing up overshoots a little (0.03 in the log): not a jump
        assert not c.update(0.5, 0.57, 0.3)["jump"]
    out = feed(c, 10, 0.5, 0.6, 0.3)                        # back to standing
    assert not out["jump"] and not out["duck"]


def test_knee_bend_before_a_jump():
    c = calibrated_controls()
    for _ in range(4):                                      # quick knee bend (0.6 torso lengths in the log): not a duck
        assert not c.update(0.5, 0.65, 0.48)["duck"]
    assert feed(c, 3, 0.5, 0.45, 0.15)["jump"]              # and the jump straight after still counts


def test_glitch_mid_jump_is_still_one_jump():
    c = calibrated_controls()
    out, jumps = c.update(0.5, 0.6, 0.3), 0
    for hip in [0.45] * 5 + [0.6] + [0.45] * 5 + [0.6] * 15:
        was = out["jump"]
        out = c.update(0.5, hip, 0.15 if hip < 0.6 else 0.3)
        jumps += out["jump"] and not was
    assert jumps == 1


def test_lanes_without_flicker():
    c = calibrated_controls()
    assert feed(c, 10, 0.35, 0.6, 0.3)["lane"] == 1         # just past the line: no flicker
    assert feed(c, 10, 0.2, 0.6, 0.3)["lane"] == 0          # clearly left
    assert feed(c, 10, 0.85, 0.6, 0.3)["lane"] == 2         # straight to the right


def test_wobbly_tracking_is_not_a_jump():
    c = Controls()
    for i in range(CALIBRATION_FRAMES + 20):                # calibration learns the wobble
        c.update(0.5, 0.6 + (0.1 if i % 2 else -0.1), -0.1)
    assert c.calibrated() and c.jump_needed > JUMP_THRESHOLD
    for i in range(30):
        assert not c.update(0.5, 0.6 + (0.1 if i % 2 else -0.1), -0.1)["jump"]
    assert feed(c, 10, 0.5, 0.45, -0.25)["jump"]            # a real jump still counts


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("all tests passed")
