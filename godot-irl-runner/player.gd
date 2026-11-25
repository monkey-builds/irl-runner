extends Node3D

const LANE_WIDTH := 2.5
const LANE_SPEED := 12.0
const JUMP_SPEED := 9.0
const GRAVITY := 25.0

var _y_velocity := 0.0

func _ready() -> void:
	Tracker.jumped.connect(_on_jumped)

func _process(delta: float) -> void:
	var target_x := (Tracker.lane - 1) * LANE_WIDTH
	position.x = lerpf(position.x, target_x, minf(LANE_SPEED * delta, 1.0))
	
	# jumping
	_y_velocity -= GRAVITY * delta
	position.y += _y_velocity * delta
	if position.y <= 0.0:
		position.y = 0.0
		_y_velocity = 0.0
	
	# duck (squash player)
	var target_scale := 0.5 if Tracker.ducking else 1.0
	scale.y = lerpf(scale.y, target_scale, minf(15.0 * delta, 1.0))

func _on_jumped() -> void:
	if position.y == 0.0:
		_y_velocity = JUMP_SPEED
