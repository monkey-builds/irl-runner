class_name Obstacles
extends Node3D
## Spawns rows of trains, barriers and overhead bars at the far end of the track and moves them toward the player.

const TRAIN := preload("res://obstacles/train.tscn")
const BARRIER := preload("res://obstacles/barrier.tscn")
const OVERHEAD_BAR := preload("res://obstacles/overhead_bar.tscn")
const SPAWN_Z := -80.0  # far end of the track
const DESPAWN_Z := 30.0  # the back of a 21 m train has passed the camera by here
const ROW_GAP := 28.0  # metres between rows, so they never bunch up however fast you go

var _until_next_row := ROW_GAP


func advance(step: float) -> void:
	for obstacle: Node3D in get_children():
		obstacle.position.z += step
		if obstacle.position.z > DESPAWN_Z:
			obstacle.queue_free()
	_until_next_row -= step
	if _until_next_row <= 0.0:
		_until_next_row += ROW_GAP
		_spawn_row()


func _spawn_row() -> void:
	var free_lane := randi_range(0, 2)  # never gets a train, so there's always a way through
	for lane in 3:
		var options: Array = [null, BARRIER, OVERHEAD_BAR]
		if lane != free_lane:
			options += [null, TRAIN]
		var scene: PackedScene = options.pick_random()
		if scene:
			var obstacle: Node3D = scene.instantiate()
			obstacle.position = Vector3(Game.lane_x(lane), 0, SPAWN_Z)
			add_child(obstacle)
