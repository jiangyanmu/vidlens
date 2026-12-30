extends Node2D
## 逐幀執行器：讀 spec 的一個鏡頭，每個 _process 依幀號取樣一次。
## 參數：-- --spec <path> --shot <id> [--frame-numbers]

const Actor := preload("res://scripts/actor.gd")
const DESIGN_WIDTH := 1920.0

var shot: Dictionary
var actors := {}
var frame := 0
var label: Label


func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var spec = read_json(_arg(args, "--spec"))
	if spec == null:
		return _fail("讀不到 spec")
	for s in spec.shots:
		if s.id == _arg(args, "--shot"):
			shot = s
	if shot.is_empty():
		return _fail("找不到鏡頭 " + _arg(args, "--shot"))
	seed(int(spec.seed))

	# 設計空間固定 1920x1080，解析度只影響縮放
	var px: float = spec.width / DESIGN_WIDTH
	var dir := "res://assets/backgrounds/%s/" % shot.background
	var bg = read_json(dir + "manifest.json")
	var sprite := Sprite2D.new()
	sprite.texture = load_art(dir + bg.file, px * shot.camera.zoom).texture
	sprite.centered = false
	sprite.scale = Vector2.ONE * DESIGN_WIDTH / sprite.texture.get_width()
	sprite.z_index = -100
	add_child(sprite)

	for id in shot.positions:
		var a := Actor.new()
		a.setup(spec.actors[id], actors.size() * 100)
		a.position = vec(shot.positions[id])
		add_child(a)
		actors[id] = a

	var cam := Camera2D.new()
	cam.position = vec(shot.camera.center)
	cam.zoom = Vector2.ONE * px * shot.camera.zoom
	add_child(cam)
	cam.make_current()

	if "--frame-numbers" in args:
		var layer := CanvasLayer.new()
		label = Label.new()
		label.add_theme_font_size_override("font_size", 64)
		label.add_theme_color_override("font_outline_color", Color.BLACK)
		label.add_theme_constant_override("outline_size", 12)
		layer.add_child(label)
		add_child(layer)
	_sample(0)


func _process(_delta: float) -> void:
	if shot.is_empty() or frame >= int(shot.frames):
		return
	_sample(frame)
	frame += 1


func _sample(f: int) -> void:
	for id in actors:
		var tracks: Array = shot.tracks.filter(
			func(t): return t.actor == id and f >= t.start and f < t.end)
		actors[id].pose(tracks, f)
	if label:
		label.text = str(f)


func _arg(args: PackedStringArray, key: String) -> String:
	var i := args.find(key)
	return args[i + 1] if i >= 0 and i + 1 < args.size() else ""


func _fail(msg: String) -> void:
	push_error(msg)
	get_tree().quit(1)


static func read_json(path: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(path))


static func vec(a: Array) -> Vector2:
	return Vector2(a[0], a[1])


## 載入 SVG 或 PNG，裁掉透明邊。回傳貼圖、每設計單位像素數、裁切偏移（像素）。
static func load_art(path: String, svg_scale: float) -> Dictionary:
	var img := Image.new()
	var density := 1.0
	if path.ends_with(".svg"):
		img.load_svg_from_string(FileAccess.get_file_as_string(path), svg_scale)
		density = svg_scale
	else:
		img.load(ProjectSettings.globalize_path(path))
	var used := img.get_used_rect()
	if used.size != img.get_size():
		# 留 2px 透明邊，旋轉後邊緣才有反鋸齒
		used = used.grow(2).intersection(Rect2i(Vector2i.ZERO, img.get_size()))
		img = img.get_region(used)
	img.generate_mipmaps()
	return {"texture": ImageTexture.create_from_image(img), "density": density, "offset": Vector2(used.position)}
