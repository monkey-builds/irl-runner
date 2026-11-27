extends Node3D

const TRACK_CHUNK := preload("res://track_chunk.tscn")
const TRAIN := preload("res://train.tscn")
const CHUNK_LENGTH := 8.0 # railroad texture is 4 long and this is scaled 2x
const CHUNK_COUNT := 12 # 96m of track total (8x12 man come on)

const LANE_WIDTH := 2.5
const SPAWN_Z := -80.0

const START_SPEED := 8.0
const MAX_SPEED := 20.0
const ACCELERATION := 0.15 # how fast you gain speed every second
const SPAWN_GAP := 28.0 # distance between obstacles so they dont get too close or bunch up when youre going fast (in meters)

static var best := 0 # static so it survives reloading when you restart

var speed := START_SPEED
var distance := 0.0
var _can_restart := false

@onready var score_label: Label = $HUD/Score
@onready var game_over_label: Label = $HUD/GameOver

const BARRIER := preload("res://barrier.tscn")
const OVERHEAD_BAR := preload("res://overhead_bar.tscn")

@onready var track: Node3D = $Track
@onready var obstacles: Node3D = $Obstacles


func _ready() -> void:
	for i in CHUNK_COUNT:
		var chunk := TRACK_CHUNK.instantiate()
		chunk.position.z = 8.0 - i * CHUNK_LENGTH
		track.add_child(chunk)
	game_over_label.hide()
	Tracker.jumped.connect(_on_jumped)


func _process(delta: float) -> void:
	speed = minf(speed + ACCELERATION * delta, MAX_SPEED)
	distance += speed * delta
	score_label.text = "%d m" % distance
	$SpawnTimer.wait_time = SPAWN_GAP / speed
	
	for chunk in track.get_children():
		chunk.position.z += speed * delta
		if chunk.position.z > 8.0:
			chunk.position.z -= CHUNK_COUNT * CHUNK_LENGTH
			chunk.shuffle()
	for obstacle in obstacles.get_children():
		obstacle.position.z += speed * delta
		if obstacle.position.z > 30.0:
			obstacle.queue_free()

func _on_spawn_timer_timeout() -> void:
	var free_lane := randi_range(0, 2)  # never gets a train, so there's always a way through
	for lane in 3:
		var options: Array = [null, BARRIER, OVERHEAD_BAR]
		if lane != free_lane:
			options += [null, TRAIN]
		var scene: PackedScene = options.pick_random()
		if scene:
			var obstacle: Node3D = scene.instantiate()
			obstacle.position = Vector3((lane - 1) * LANE_WIDTH, 0, SPAWN_Z)
			obstacles.add_child(obstacle)

func crash() -> void:
	if not is_processing():
		return # already crashed
	set_process(false) # freezes everything
	$Player.set_process(false)
	$Player/Character/AnimationPlayer.pause()
	$SpawnTimer.stop()
	best = maxi(best, int(distance))
	game_over_label.text = "CRASHED\n%d m  (best %d m)\n\njump to go again" % [distance, best]
	game_over_label.show()
	await get_tree().create_timer(1.0).timeout # in case you jumped as you crashed, this prevents you restarting instantly
	_can_restart = true

func _on_jumped() -> void:
	if _can_restart:
		get_tree().reload_current_scene()
