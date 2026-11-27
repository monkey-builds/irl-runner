extends Camera3D

@onready var player: Node3D = $"../Player"
@onready var start := position # where camera is placed in editor


func _process(delta: float) -> void:
	position.x = lerpf(position.x, start.x + player.position.x * 0.5, minf(5.0 * delta, 1.0)) # follows a bit for each lane change so you can clearly see, in case a fat train is covering something
	position.y = lerpf(position.y, start.y + player.position.y * 0.7, minf(2.0 * delta, 1.0)) # rises with you when you're on a train so you can see more incoming
