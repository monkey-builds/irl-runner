class_name Train
extends Area3D
## A 4-car subway train blocking one lane. You can land on its roof and ride it.

# measurements of train.tscn relative to this node (the cars are scaled x2)
const ROOF := 3.35  # subway car is 1.57 tall, scaled x2, sitting on 0.2 rails
const FRONT := 2.6  # front of the first car
const BACK := -18.2  # back of the last car
const HALF_WIDTH := 1.1


func front_z() -> float:
	return position.z + FRONT


func in_lane_of(x: float) -> bool:
	return absf(position.x - x) < HALF_WIDTH


## whether something at `pos`, `half_depth` deep, overlaps this train from front to back and is in its lane
func spans(pos: Vector3, half_depth: float) -> bool:
	return in_lane_of(pos.x) and position.z + BACK < pos.z + half_depth and pos.z - half_depth < front_z()
