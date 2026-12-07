class_name Obstacles
extends Node3D
## Spawns rows of trains, barriers and overhead bars at the far end of the track and moves them toward the player.

const TRAIN := preload("res://obstacles/train.tscn")
const BARRIER := preload("res://obstacles/barrier.tscn")
const OVERHEAD_BAR := preload("res://obstacles/overhead_bar.tscn")
const COIN := preload("res://obstacles/coin.tscn")
const COIN_SPACING := 2.5
const TRAIL_CHANCE := 0.7 # chance each part between rows has coins
const SWITCH_CHANCE := 0.4 # chance the trail hops onto the next lane

const SPAWN_Z := -80.0  # far end of the track
const DESPAWN_Z := 30.0  # the back of a 21 m train has passed the camera by here
const ROW_GAP := 28.0  # metres between rows, so they never bunch up however fast you go
const FIRST_ROW_Z := -40.0  # where the first row starts: 40 m away, 5 s at the starting speed

var _until_next_row := ROW_GAP
var _trail_lane := 1  # carries over between stretches, so trails make long straight lines


# fill the track with rows from the start, otherwise the first one only reaches you after ~110 m
func _ready() -> void:
	var z := FIRST_ROW_Z
	while z > SPAWN_Z:
		_spawn_row(z)
		z -= ROW_GAP
	_until_next_row = SPAWN_Z - z  # the next row spawns once its spot has moved up to the far end of the track


func advance(step: float) -> void:
	for obstacle: Node3D in get_children():
		obstacle.position.z += step
		if obstacle.position.z > DESPAWN_Z:
			obstacle.queue_free()
	_until_next_row -= step
	if _until_next_row <= 0.0:
		_until_next_row += ROW_GAP
		_spawn_row(SPAWN_Z)


func _spawn_row(z: float) -> void:
	var free_lane := randi_range(0, 2)  # never gets a train, so there's always a way through
	var row: Array[PackedScene] = []  # what went in each lane (null = nothing)
	for lane in 3:
		var options: Array = [null, BARRIER, OVERHEAD_BAR]
		if lane != free_lane:
			options += [null, TRAIN]
		var scene: PackedScene = options.pick_random()
		row.append(scene)
		if scene:
			var obstacle: Node3D = scene.instantiate()
			obstacle.position = Vector3(Game.lane_x(lane), 0, z)
			add_child(obstacle)
	_spawn_trail(row, z)


# coins from 5 m in front of this row to just before the next row, sometimes hops a lane halfway
func _spawn_trail(row: Array[PackedScene], z: float) -> void:
	if randf() > TRAIL_CHANCE:
		return
	var count := int(ROW_GAP / COIN_SPACING)
	var switch_at := randi_range(3, count - 3) if randf() < SWITCH_CHANCE else -1
	for i in count:
		var dz := 5.0 - i * COIN_SPACING  # distance from this row's obstacles
		if i == switch_at:
			var target: int = _trail_lane + (1 if _trail_lane == 0 else -1 if _trail_lane == 2 else [-1, 1].pick_random())
			if row[_trail_lane] != TRAIN and row[target] != TRAIN:  # never strand coins on a roof you can't reach
				_trail_lane = target
		var coin: Coin = COIN.instantiate()
		coin.position = Vector3(Game.lane_x(_trail_lane), _coin_height(row[_trail_lane], dz), z + dz)
		add_child(coin)


# how high a coin sits, given what's in its lane and how far it is from it
func _coin_height(obstacle: PackedScene, dz: float) -> float:
	if obstacle == TRAIN and dz > Train.BACK and dz < Train.FRONT:
		return Train.ROOF + 1.0  # along the roof
	if obstacle == BARRIER:
		return 1.0 + 3.0 * maxf(0.0, 1.0 - pow(dz / 5.0, 2))  # an arc over it, peaking at 4 m like your jump
	if obstacle == OVERHEAD_BAR and absf(dz) < 1.5:
		return 0.5  # low, so you duck through them
	return 1.0
