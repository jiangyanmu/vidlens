extends Skeleton2D
## 由 rig（骨架）和 skin（外觀）組裝人物，每幀從待機姿勢重建，沒有跨幀狀態。

const Main := preload("res://scripts/main.gd")
const LAYERS := ["body", "arm", "face"]  # 後者覆蓋前者
const ART_SCALE := 2.0

var bones := {}
var rest := {}      # 骨骼 -> 相對父骨骼的位置
var slots := {}     # slot -> {variant: Sprite2D}
var defaults := {}  # slot -> 預設 variant
var clips := {}


func setup(def: Dictionary, z_base: int) -> void:
	var rig: Dictionary = Main.read_json("res://assets/rigs/%s.json" % def.rig)
	var dir := "res://assets/characters/%s/" % def.skin
	var skin: Dictionary = Main.read_json(dir + "manifest.json")

	for id in rig.bones:
		var b: Dictionary = rig.bones[id]
		var bone := Bone2D.new()
		bone.name = id
		bone.set_autocalculate_length_and_angle(false)
		bone.set_length(16)
		var at := Main.vec(b.at)
		rest[id] = at - Main.vec(rig.bones[b.parent].at) if b.parent else at
		bone.position = rest[id]
		bone.rest = bone.transform
		(bones[b.parent] if b.parent else self).add_child(bone)
		bones[id] = bone

	for id in rig.markers:
		var m := Marker2D.new()
		m.name = id
		m.position = Main.vec(rig.markers[id].at) - Main.vec(rig.bones[rig.markers[id].bone].at)
		bones[rig.markers[id].bone].add_child(m)

	z_index = z_base - 1  # 自己只畫腳下的影子，墊在所有分件後面
	# 所有分件共用同一張畫布座標，所以不需要逐件填樞紐點
	var origin := Main.vec(skin.canvas)
	defaults = skin.defaults
	for i in skin.parts.size():
		var p: Dictionary = skin.parts[i]
		var art := Main.load_art(dir + p.file, ART_SCALE)
		var s := Sprite2D.new()
		s.texture = art.texture
		s.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		s.centered = false
		s.scale = Vector2.ONE / art.density
		s.position = origin + art.offset / art.density - Main.vec(rig.bones[p.bone].at)
		s.z_as_relative = false
		s.z_index = z_base + i
		bones[p.bone].add_child(s)
		if p.has("slot"):
			slots.get_or_add(p.slot, {})[p.variant] = s


func _draw() -> void:
	draw_set_transform(Vector2(8, -4), 0.0, Vector2(1.0, 0.14))
	draw_circle(Vector2.ZERO, 105, Color(0.16, 0.12, 0.14, 0.35), true, -1.0, true)


func pose(tracks: Array, frame: int) -> void:
	var rot := {}
	var pos := {}
	var shown := defaults.duplicate()
	for layer in LAYERS:
		for t in tracks:
			if t.layer != layer:
				continue
			var clip := _clip(t.clip)
			var length := int(clip.length)
			var f := frame - int(t.start)
			if clip.loop:
				f = f % length
			# 片段頭尾與下層姿勢混合，進出不跳動
			var w := 1.0
			if clip.has("blend"):
				w = smoothstep(0.0, 1.0, minf(f, length - f) / float(clip.blend))
			for b in clip.get("rotation", {}):
				rot[b] = lerpf(rot.get(b, 0.0), _key(clip.rotation[b], f).x, w)
			for b in clip.get("position", {}):
				pos[b] = pos.get(b, Vector2.ZERO).lerp(_key(clip.position[b], f), w)
			for s in clip.get("swap", {}):
				for k in clip.swap[s]:
					if f >= k[0]:
						shown[s] = k[1]
	for id in bones:
		bones[id].rotation_degrees = rot.get(id, 0.0)
		bones[id].position = rest[id] + pos.get(id, Vector2.ZERO)
	for s in slots:
		for v in slots[s]:
			slots[s][v].visible = v == shown[s]


func _clip(id: String) -> Dictionary:
	if not clips.has(id):
		clips[id] = Main.read_json("res://assets/actions/%s.json" % id)
	return clips[id]


## 關鍵幀 [[幀, x, y?], ...] 之間用 smoothstep 緩動。
func _key(keys: Array, f: int) -> Vector2:
	var prev: Array = keys[0]
	for k in keys:
		if k[0] >= f:
			var span: float = k[0] - prev[0]
			var w := smoothstep(0.0, 1.0, (f - prev[0]) / span) if span > 0 else 1.0
			return _val(prev).lerp(_val(k), w)
		prev = k
	return _val(prev)


func _val(k: Array) -> Vector2:
	return Vector2(k[1], k[2] if k.size() > 2 else 0.0)
