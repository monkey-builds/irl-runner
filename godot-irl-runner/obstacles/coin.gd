class_name Coin
extends Area3D

const APPEAR_Z := -80.0 # trails are laid out past the end of the track, so they stay hidden until they're over it

# just spins in place, and shows up once it's over the track
func _process(delta: float) -> void:
	rotate_y(4.0 * delta)
	visible = global_position.z > APPEAR_Z
