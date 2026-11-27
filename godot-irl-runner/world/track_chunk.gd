class_name TrackChunk
extends Node3D

const BUILDINGS := [
	preload("res://models/buildings/building-a.glb"),
	preload("res://models/buildings/building-b.glb"),
	preload("res://models/buildings/building-c.glb"),
	preload("res://models/buildings/building-d.glb"),
	preload("res://models/buildings/building-f.glb"),
	preload("res://models/buildings/building-g.glb"),
	preload("res://models/buildings/building-h.glb"),
]
const LENGTH := 8.0  # railroad-straight is 4 long, scaled x2
const BUILDING_SCALE := 8.0  # kit buildings are ~1 unit wide, this makes them ~8 m: one per chunk
const SIDE_X := 8.5  # tracks end at 3.5, 1 m gap, then half a building

var _buildings: Array[Node3D] = []

func _ready() -> void:
	shuffle()

# new random building on each side, called again every time the chunk loops to the back
func shuffle() -> void:
	for building in _buildings:
		building.queue_free()
	_buildings.clear()
	for side in [-1, 1]:
		var building: Node3D = BUILDINGS.pick_random().instantiate()
		building.scale = Vector3.ONE * BUILDING_SCALE
		building.position = Vector3(side * SIDE_X, 0, LENGTH / 2)
		building.rotation_degrees.y = -90 * side  # the fronts (with the doors) face the track
		add_child(building)
		_buildings.append(building)
