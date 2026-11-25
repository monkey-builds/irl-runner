extends Node

# listens for Python body tracker on UDP port 4242

signal jumped

const PORT := 4242

var lane := 1 # 0 = left, 1 = mid, 2 = right
var ducking := false
var tracked := false

var _udp := PacketPeerUDP.new()
var _was_jumping := false
var _tracker_ducking := false

func _ready() -> void:
	if _udp.bind(PORT, "127.0.0.1") != OK:
		push_error("Couldn't listen on port %d" % PORT)

func _process(_delta: float) -> void:
	while _udp.get_available_packet_count() > 0:
		var data = JSON.parse_string(_udp.get_packet().get_string_from_utf8())
		if data is Dictionary:
			tracked = data["tracked"]
			lane = int(data["lane"])
			_tracker_ducking = data["duck"]
			if data["jump"] and not _was_jumping: # so jumping only fires once
				jumped.emit()
			_was_jumping = data["jump"]
	
	ducking = _tracker_ducking or Input.is_action_pressed("ui_down")

# so i can test it with keyboard
func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_left"):
		lane = max(lane - 1, 0)
	elif event.is_action_pressed("ui_right"):
		lane = min(lane + 1, 2)
	elif event.is_action_pressed("ui_up"):
		jumped.emit()
