extends Node3D

const LANE_WIDTH := 2.5
const LANE_SPEED := 12.0
const JUMP_SPEED := 18.0  # peaks at about 4 m, high enough to land on a train roof
const GRAVITY := 40.0  # stronger gravity so the big jump doesn't feel floaty
const HOVER_TIME := 0.6  # jumped early: float for up to this long, waiting for the train
const LEDGE_ASSIST := 0.5  # jumped late: still land on the roof from this far below it

# train.tscn measurements, relative to the Train node
const TRAIN_ROOF := 3.35  # subway car is 1.57 tall, scaled x2, sitting on 0.2 rails
const TRAIN_FRONT := 2.6  # front of the first car
const TRAIN_BACK := -18.2  # back of the last car
const TRAIN_HALF_WIDTH := 1.1
const HITBOX_HALF_DEPTH := 0.35  # Hitbox box is 0.7 deep

var _y_velocity := 0.0
var _on_ground := true

@onready var anim: AnimationPlayer = $Character/AnimationPlayer

func _ready() -> void:
	Tracker.jumped.connect(_on_jumped)
	$Hitbox.area_entered.connect(_on_hit)
	var skin := StandardMaterial3D.new()
	skin.albedo_texture = preload("res://models/player/Skins/skaterMaleA.png")
	$Character/Root/Skeleton3D/characterMedium.material_override = skin
	var run := anim.get_animation_library("run")
	run.get_animation(run.get_animation_list()[1]).loop_mode = Animation.LOOP_LINEAR

func _on_hit(_area: Area3D) -> void:
	get_parent().crash()

func _process(delta: float) -> void:
	var target_x := (Tracker.lane - 1) * LANE_WIDTH
	position.x = lerpf(position.x, target_x, minf(LANE_SPEED * delta, 1.0))

	# jumping and falling, onto the ground or a train roof
	var ground := _ground_height()
	_y_velocity -= GRAVITY * delta
	if _y_velocity < 0.0 and position.y >= TRAIN_ROOF and _train_coming():
		_y_velocity = 0.0  # jumped early: hover until the train is under you
	position.y += _y_velocity * delta
	_on_ground = position.y <= ground
	if _on_ground:
		position.y = ground
		_y_velocity = 0.0

	# duck (squash player)
	var target_scale := 0.5 if Tracker.ducking else 1.0
	scale.y = lerpf(scale.y, target_scale, minf(15.0 * delta, 1.0))
	
	_play("run" if _on_ground else "jump")

func _in_my_lane(train: Node3D) -> bool:
	return absf(train.position.x - position.x) < TRAIN_HALF_WIDTH

func _ground_height() -> float:
	for train in get_tree().get_nodes_in_group("train"):
		var under_me: bool = _in_my_lane(train) \
			and train.position.z + TRAIN_BACK < position.z + HITBOX_HALF_DEPTH \
			and position.z - HITBOX_HALF_DEPTH < train.position.z + TRAIN_FRONT
		# only roofs you're (nearly) above count, otherwise running into the front would teleport you on top
		if under_me and position.y >= TRAIN_ROOF - LEDGE_ASSIST:
			return TRAIN_ROOF
	return 0.0

func _train_coming() -> bool:
	var reach: float = get_parent().speed * HOVER_TIME  # how far a train travels while you hover
	for train in get_tree().get_nodes_in_group("train"):
		var front: float = train.position.z + TRAIN_FRONT
		if _in_my_lane(train) and front < position.z and position.z - front < reach:
			return true
	return false

func _on_jumped() -> void:
	if _on_ground:
		_y_velocity = JUMP_SPEED

# plays the animation from the library ("run", "jump", "idle")
func _play(library: String) -> void:
	var animation: String = library + "/" + anim.get_animation_library(library).get_animation_list()[1]
	if anim.current_animation != animation:
		anim.play(animation, 0.15)  # blend it in over 0.15 s instead of snapping
