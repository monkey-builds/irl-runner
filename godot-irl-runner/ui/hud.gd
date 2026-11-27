class_name Hud
extends CanvasLayer
## The distance counter while you run, and the crash screen.

@onready var score: Label = $Score
@onready var game_over: Label = $GameOver


func _ready() -> void:
	game_over.hide()


func show_score(distance: float) -> void:
	score.text = "%d m" % distance


func show_game_over(distance: float, best: int) -> void:
	game_over.text = "CRASHED\n%d m  (best %d m)\n\njump to go again" % [distance, best]
	game_over.show()
