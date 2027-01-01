extends Node3D

# First frame, image, camera start and end (center x, y, height).
const SHOTS = [
	[0, "mist", Vector3(783,481,837), Vector3(900,432,759)],
	[120, "tree", Vector3(835,470,934), Vector3(844,497,831)],
	[270, "tea", Vector3(845,465,885), Vector3(780,427,733)],
	[390, "memory", Vector3(830,463,903), Vector3(668,397,681)],
	[564, "swordsman_concept", Vector3(870,453,783), Vector3(957,400,674)],
	[684, "ready", Vector3(793,424,789), Vector3(836,466,921)],
	[806, "grip", Vector3(820,462,815), Vector3(805,449,550)],
	[849, "swordsman_concept", Vector3(932,408,695), Vector3(968,425,496)],
	[984, "cast", Vector3(813,478,898), Vector3(836,470,935)],
	[1087, "tree", Vector3(1076,494,639), Vector3(1238,404,459)],
	[1165, "bud", Vector3(859,465,854), Vector3(819,405,586)],
	[1238, "tree", Vector3(1073,374,637), Vector3(834,469,933)],
	[1392, "silver", Vector3(836,470,925), Vector3(976,436,682)],
	[1599, "tea", Vector3(850,466,907), Vector3(1023,477,625)],
	[1710, "bloom", Vector3(829,490,832), Vector3(836,470,939)],
	[1800]
]
const FPS = 30
var parts = preload("res://limbs.gd").new()
var lips = JSON.parse_string(FileAccess.get_file_as_string("res://lips.json"))
var lens := Camera3D.new()
var art := ShaderMaterial.new()
var hero := ShaderMaterial.new()
var images := {}
var stage: MeshInstance3D
var closeup: MeshInstance3D
var petals: Array[MeshInstance3D] = []
var timeline: Array[int] = []
var last := -1
var index := 0

func plane(mat: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var grid := QuadMesh.new()
	grid.size = Vector2(1672,941)
	grid.subdivide_width = 236
	grid.subdivide_depth = 136
	node.mesh = grid
	node.custom_aabb = AABB(Vector3(-300,-1200,-1700),Vector3(2500,1400,3300))
	node.material_override = mat
	add_child(node)
	return node

func _ready():
	var base := ProjectSettings.globalize_path("res://").path_join("../")
	lens.projection = Camera3D.PROJECTION_ORTHOGONAL
	lens.far = 6500
	add_child(lens)
	for i in range(SHOTS.size()-1):
		var name_id: String = SHOTS[i][1]
		if not images.has(name_id):
			var img := Image.load_from_file(base+name_id+".png")
			assert(img != null)
			img.generate_mipmaps()
			images[name_id] = ImageTexture.create_from_image(img)
	for asset in ["bare_master","bare_cast","bare_tree","bare_silver"]:
		var source := Image.load_from_file(base+asset+".png")
		source.generate_mipmaps()
		images[asset]=ImageTexture.create_from_image(source)
	parts.build(self,images)
	art.shader = load("res://spring.gdshader")
	art.set_shader_parameter("flowers", images["bloom"])
	stage = plane(art)
	hero.shader = load("res://talk.gdshader")
	hero.set_shader_parameter("art",images["swordsman_concept"])
	closeup = plane(hero)
	closeup.position.z = 400
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-27,-42,0)
	sun.light_energy = 1.25
	add_child(sun)
	var shape := petal_mesh()
	seed(302)
	for i in range(116):
		var flower := MeshInstance3D.new()
		flower.mesh = shape
		var satin := StandardMaterial3D.new()
		satin.cull_mode = BaseMaterial3D.CULL_DISABLED
		satin.albedo_color = Color("e87591").lerp(Color("fff1da"),randf())
		satin.emission_enabled = true
		satin.emission = satin.albedo_color * .68
		flower.material_override = satin
		add_child(flower)
		petals.append(flower)
	if "--poses" in OS.get_cmdline_user_args():
		timeline.assign([120,129,138,143,154,161,168,173,183,189,197,203,210,217,234,244,429,502,616,617,621,853,880,1003,1009,1012,1015,1019,1031,1445])
	elif "--check" in OS.get_cmdline_user_args():
		for i in range(SHOTS.size()-1):
			for part in [.08,.48,.89]:
				timeline.append(roundi(lerpf(SHOTS[i][0],SHOTS[i+1][0],part)))
	else:
		timeline.assign(range(1800))
	pose(timeline[0])

func petal_mesh() -> ArrayMesh:
	var surface := SurfaceTool.new()
	surface.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 9:
		for side in [-1.0,1.0]:
			for point: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.ONE, Vector2.ZERO, Vector2.ONE, Vector2.DOWN]:
				var u := (i+point.x)/9.0
				var width := pow(maxf(0,sin(PI*u)),.57)*(.58+u*.8)
				var v: float = side*point.y*width
				surface.add_vertex(Vector3((u-.5)*25,v*9,4*v*v+6*u*u))
	surface.generate_normals()
	return surface.commit()

func atmosphere(shot: int, t: float, age: float):
	var warm := shot in [3,11,12,13,14]
	for i in petals.size():
		var item := petals[i]
		var phase := 11.7*i
		var size := .23+.78*absf(sin(phase))
		if shot==13 and i==0:
			var h := minf(t/.43,1.0)
			item.visible = true
			item.position = Vector3(1080+205*(1-h)+50*sin(h*TAU),-507+560*(1-h),810)
			item.rotation = Vector3(h*7.4,h*PI,-h*2.94)
			item.scale = Vector3.ONE*2.45
			continue
		if i>= (104 if warm else 54) or (shot==13 and i>12):
			item.visible=false
			continue
		var x := fposmod(i*249.33-age*(69+107*size),2000)-160+47*sin(phase+age*2.3)
		var y := fposmod(i*417.4+age*(47+85*size),1178)-118+19*sin(phase+age*3.2)
		var fade := 1.0
		if shot==11:
			fade = smoothstep(.2,.62,t)
		if shot==12 or shot==3:
			var face := Vector2(1040,387) if shot==12 else Vector2(596,304)
			fade *= smoothstep(214,309,face.distance_to(Vector2(x,y)))
		if shot in [4,7]:
			fade *= smoothstep(224,323,Vector2(968,377).distance_to(Vector2(x,y)))
		item.visible = fade>.02
		item.position = Vector3(x,-y,860+125*sin(phase+age))
		item.rotation = Vector3(phase+age*3.7,phase*.42+age*2.5,.89*sin(age*3+phase))
		item.scale = Vector3.ONE*fade*size*(1.06 if warm else .18)
		var mat := item.material_override as StandardMaterial3D
		mat.emission = mat.albedo_color*.72 if warm else Color(.96,.93,.87)

func eyelid(t: float, start: float, duration: float) -> float:
	var phase := (t-start)/duration
	return smoothstep(0.,.78,phase)*(1.-smoothstep(1.10,2.46,phase))

func pose(frame: int):
	var shot := 0
	while frame>=SHOTS[shot+1][0]:
		shot+=1
	var local: int = frame-SHOTS[shot][0]
	var t := local/float(SHOTS[shot+1][0]-SHOTS[shot][0]-1)
	var age := frame/float(FPS)
	if last!=shot:
		last=shot
		closeup.visible=shot in [4,7]
		var key: String = "mist" if closeup.visible else SHOTS[shot][1]
		key = {1:"bare_tree",3:"bare_master",8:"bare_cast",12:"bare_silver"}.get(shot,key)
		art.set_shader_parameter("plate",images[key])
		art.set_shader_parameter("shot",shot)
	art.set_shader_parameter("age",age)
	art.set_shader_parameter("t",t)
	parts.pose(shot,t)
	var voice := Vector2(lips[frame][0],lips[frame][1])
	hero.set_shader_parameter("voice",voice)
	art.set_shader_parameter("voice",voice)
	var eye := eyelid(t, .198, .026)
	if shot==12:
		eye=eyelid(t,.23,.024)+eyelid(t,.665,.029)
	art.set_shader_parameter("closing",eye)
	if closeup.visible:
		# The eyes reach their new target before the skull settles.
		var glance := smoothstep(.085,.123,t)-smoothstep(.413,.442,t)
		var look_up := smoothstep(.463,.58,t)
		var blink := eyelid(t,.413,.037)
		var gaze := Vector2(-6.,3.)*glance + Vector2(4.,-2.)*look_up
		var dip := smoothstep(.133,.297,t)-look_up
		var accent := smoothstep(.602,.664,t)-smoothstep(.669,.769,t)
		var tilt := -.085*dip+.062*look_up-.052*accent
		var attention := -.57*dip+.51*look_up
		var brow := .61*look_up-.34*accent
		if shot==7:
			var aim := smoothstep(.288,.325,t)
			var decide := smoothstep(.345,.52,t)
			var nod := smoothstep(.572,.654,t)-smoothstep(.662,.802,t)
			blink=1.-smoothstep(.042,.121,t)
			gaze=Vector2(-5.,5.).lerp(Vector2(3.,-1.5),aim)-Vector2(2.,0.)*smoothstep(.883,.917,t)
			dip=1.-decide+.48*nod
			tilt=-.095+.159*decide-.065*nod-.046*smoothstep(.828,.995,t)
			attention=-.29+1.16*decide
			brow=.67*(1.-decide)-.61*smoothstep(.626,.833,t)
		hero.set_shader_parameter("seconds",age)
		hero.set_shader_parameter("blink",blink)
		hero.set_shader_parameter("attention",attention)
		hero.set_shader_parameter("breath",sin(age*2.05))
		hero.set_shader_parameter("dip",dip)
		hero.set_shader_parameter("tilt",tilt)
		hero.set_shader_parameter("brow",brow)
		hero.set_shader_parameter("gaze",gaze)
	var dolly := smoothstep(-.17,1.14,t)
	if shot==8:
		dolly=1-pow(1.0-t,5)
	if shot==9:
		dolly=smoothstep(.17,1.07,t)
	var view: Vector3 = SHOTS[shot][2].lerp(SHOTS[shot][3],dolly)
	if shot==9:
		view.y += 10*exp(-pow((t-.49)*14,2))*sin(t*167)
	lens.size=view.z
	var target := Vector3(view.x,-view.y,0)
	lens.position=target+Vector3(85.0*(t-.5),0,2600)
	lens.look_at(target)
	atmosphere(shot,t,age)

func _process(_delta: float):
	if index<timeline.size():
		pose(timeline[index])
		index+=1
