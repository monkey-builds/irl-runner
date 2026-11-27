class_name Track
extends Node3D
## Endless track: a line of chunks that loops, each chunk jumping to the back once it passes the camera.

const CHUNK := preload("res://world/track_chunk.tscn")
const CHUNK_COUNT := 12  # 96 m of track, enough to reach the horizon
const BEHIND_CAMERA := 8.0  # the camera sits at z = 6


func _ready() -> void:
	for i in CHUNK_COUNT:
		var chunk: TrackChunk = CHUNK.instantiate()
		chunk.position.z = BEHIND_CAMERA - i * TrackChunk.LENGTH
		add_child(chunk)


func advance(step: float) -> void:
	for chunk: TrackChunk in get_children():
		chunk.position.z += step
		if chunk.position.z > BEHIND_CAMERA:
			chunk.position.z -= CHUNK_COUNT * TrackChunk.LENGTH
			chunk.shuffle()
