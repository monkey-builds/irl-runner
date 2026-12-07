class_name Player
extends Node3D
## Changes lanes, jumps (onto train roofs too) and ducks, driven by the body tracker or the keyboard.

signal crashed
signal coin_collected

const LANE_SPEED := 12.0
const JUMP_SPEED := 18.0  # peaks at about 4 m, high enough to land on a train roof
const GRAVITY := 40.0  # stronger gravity so the big jump doesn't feel floaty
const HOVER_TIME := 0.6  # jumped early: float for up to this long, waiting for the train
const LEDGE_ASSIST := 0.5  # jumped late: still land on the roof from this far below it
const DUCK_SCALE := 0.5  # ducking squashes you to half height
const HITBOX_HALF_DEPTH := 0.35  # Hitbox box is 0.7 deep
const SKIN := preload("res://models/player/Skins/skaterMaleA.png")

var world_speed := 0.0  # set by Game every frame, for how far a train travels while you hover

var _y_velocity := 0.0
var _on_ground := true

@onready var anim: AnimationPlayer = $Character/AnimationPlayer
@onready var jump_sound: AudioStreamPlayer = $JumpSound
@onready var coin_sound: AudioStreamPlayer = $CoinSound


func _ready() -> void:
	Tracker.jumped.connect(_on_jumped)
	$Hitbox.area_entered.connect(_on_hit)
	# the imported model's material is locked in the editor, so the skin goes on in code
	var skin := StandardMaterial3D.new()
	skin.albedo_texture = SKIN
	$Character/Root/Skeleton3D/characterMedium.material_override = skin
	anim.get_animation(_clip("run")).loop_mode = Animation.LOOP_LINEAR


## stops moving and holds the current pose (the crash freeze-frame)
func freeze() -> void:
	set_process(false)
	anim.pause()


func _process(delta: float) -> void:
	position.x = lerpf(position.x, Game.lane_x(Tracker.lane), minf(LANE_SPEED * delta, 1.0))
	_move_vertically(delta)
	scale.y = lerpf(scale.y, DUCK_SCALE if Tracker.ducking else 1.0, minf(15.0 * delta, 1.0))
	_play("run" if _on_ground else "jump")


# jumping and falling, onto the ground or a train roof
func _move_vertically(delta: float) -> void:
	var ground := _ground_height()
	_y_velocity -= GRAVITY * delta
	if _y_velocity < 0.0 and position.y >= Train.ROOF and _train_coming():
		_y_velocity = 0.0  # jumped early: hover until the train is under you
	position.y += _y_velocity * delta
	_on_ground = position.y <= ground
	if _on_ground:
		position.y = ground
		_y_velocity = 0.0


func _ground_height() -> float:
	for train: Train in get_tree().get_nodes_in_group("train"):
		# only roofs you're (nearly) above count, otherwise running into the front would teleport you on top
		if train.spans(position, HITBOX_HALF_DEPTH) and position.y >= Train.ROOF - LEDGE_ASSIST:
			return Train.ROOF
	return 0.0


func _train_coming() -> bool:
	var reach := world_speed * HOVER_TIME
	for train: Train in get_tree().get_nodes_in_group("train"):
		var gap := position.z - train.front_z()
		if train.in_lane_of(position.x) and gap > 0.0 and gap < reach:
			return true
	return false


func _on_hit(area: Area3D) -> void:
	if area is Coin:
		area.queue_free()
		coin_sound.pitch_scale = randf_range(0.95, 1.15)  # has a slight variation so a row of coins doesn't sound robotic
		coin_sound.play()
		coin_collected.emit()
	else:
		crashed.emit()


func _on_jumped() -> void:
	if _on_ground:
		_y_velocity = JUMP_SPEED
		jump_sound.play()


# each Kenney animation file holds a T-pose clip ("Root|0.Targeting Pose") and then the real one ("Root|Run")
func _clip(library: String) -> String:
	return library + "/" + anim.get_animation_library(library).get_animation_list()[1]


func _play(library: String) -> void:
	var clip := _clip(library)
	if anim.current_animation != clip:
		anim.play(clip, 0.15)  # blend into it over 0.15 s instead of snapping
