class_name Game
extends Node3D
## Game flow: speed, distance, crashing and restarting.
## The player stays at z = 0 and the world moves toward them.

const LANE_WIDTH := 2.5
const START_SPEED := 8.0
const MAX_SPEED := 20.0
const ACCELERATION := 0.15  # speed gained per second, reaches max after ~80 s

static var best := 0  # static so it survives the scene reload when you restart

var speed := START_SPEED
var distance := 0.0
var coins := 0
var _can_restart := false

@onready var player: Player = $Player
@onready var track: Track = $Track
@onready var obstacles: Obstacles = $Obstacles
@onready var hud: Hud = $HUD
@onready var music: AudioStreamPlayer = $Music
@onready var crash_sound: AudioStreamPlayer = $CrashSound


## x position of lane 0 (left), 1 (middle) or 2 (right)
static func lane_x(lane: int) -> float:
	return (lane - 1) * LANE_WIDTH


func _ready() -> void:
	player.crashed.connect(_on_crashed)
	Tracker.jumped.connect(_on_jumped)
	player.coin_collected.connect(_on_coin_collected)


func _process(delta: float) -> void:
	speed = minf(speed + ACCELERATION * delta, MAX_SPEED)
	var step := speed * delta
	distance += step
	track.advance(step)
	obstacles.advance(step)
	player.world_speed = speed
	hud.show_score(distance, coins)


func _on_crashed() -> void:
	if not is_processing():
		return  # already crashed (you can touch two things at once)
	set_process(false)  # freezes the world
	player.freeze()
	crash_sound.play()
	music.stop()
	best = maxi(best, int(distance))
	hud.show_game_over(distance, coins, best)
	await get_tree().create_timer(1.0).timeout  # so the jump you crashed with doesn't restart instantly
	_can_restart = true


func _on_jumped() -> void:
	if _can_restart:
		get_tree().reload_current_scene()


func _on_coin_collected() -> void:
	coins += 1
