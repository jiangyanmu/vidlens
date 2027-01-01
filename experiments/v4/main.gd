extends Node2D
var root="../../output/"
var rig=JSON.parse_string(FileAccess.get_file_as_string("res://actor.json").trim_prefix("\ufeff"))
var move=JSON.parse_string(FileAccess.get_file_as_string("res://strike.json").trim_prefix("\ufeff"))
var mode=OS.get_cmdline_user_args()[0]
var sk=Skeleton2D.new()
var b={}
var pt={}
var frame=0
var sword=Polygon2D.new()
var layer=Node2D.new()
var art
var trail=[]
var log_file
func tex(path):
	return ImageTexture.create_from_image(Image.load_from_file(ProjectSettings.globalize_path("res://"+root+path)))
func curve(key,i=1):
	var keys=move[key]
	for k in range(1,keys.size()):
		if frame<=keys[k][0]:
			return lerpf(keys[k-1][i],keys[k][i],smoothstep(keys[k-1][0],keys[k][0],frame))
	return keys[-1][i]
func poly(node,coords,origin=Vector2.ZERO):
	var points=PackedVector2Array()
	for i in range(0,coords.size(),2):
		points.append(Vector2(coords[i],coords[i+1]))
	var uv=points.duplicate()
	for i in uv.size():uv[i]*=2.
	node.uv=uv
	for i in points.size():
		points[i]-=origin
	node.polygon=points
	node.texture=art
func _ready():
	scale=Vector2.ONE*1.51
	position=Vector2(10,3)
	var bg=Sprite2D.new()
	bg.texture=tex("v4/plate.png")
	bg.position=Vector2(417,232)
	bg.scale=Vector2(860,485)/bg.texture.get_size()
	add_child(bg)
	add_child(sk)
	art=tex(rig.art)
	for id in rig.bones:
		var d=rig.bones[id]
		pt[id]=Vector2(d[1],d[2])
		var bone=Bone2D.new()
		bone.name=id
		bone.set_autocalculate_length_and_angle(false)
		bone.length=40
		b[id]=bone
		b.get(d[0],sk).add_child(bone)
		bone.position=pt[id]-pt.get(d[0],Vector2.ZERO)
		bone.rest=bone.transform
	for d in rig.parts:
		var p=Polygon2D.new()
		add_child(p)
		poly(p,d[4])
		p.skeleton=p.get_path_to(sk)
		var w=PackedFloat32Array()
		var v=PackedFloat32Array()
		for a in p.polygon:
			var f=0.
			if d[1]!="":
				f=smoothstep(d[2]-d[3],d[2]+d[3],a.y if d.size()>5 else a.x)
				if d[0]=="rear": f=1.-f
			w.append(1.-f)
			v.append(f)
		p.add_bone(sk.get_path_to(b[d[0]]),w)
		if d[1]!="": p.add_bone(sk.get_path_to(b[d[1]]),v)
	b.hand.add_child(sword)
	sword.z_index=1
	poly(sword,rig.weapon,pt.hand)
	add_child(layer)
	layer.z_index=2
	layer.draw.connect(overlay)
	log_file=FileAccess.open("res://../../output/v4/"+mode+".csv",FileAccess.WRITE)
	log_file.store_line("frame,hip_x,hip_y,foot_x,foot_y,rear_x,rear_y,length")
func pos(id):
	return to_local(b[id].global_position)
func angle(id,a):
	b[id].global_rotation=a
func leg(u,k,end,target,sign_dir):
	var delta=target-pos(u)
	var a=pt[k]-pt[u]
	var c=pt[end]-pt[k]
	var r=clampf(delta.length(),abs(a.length()-c.length())+1,a.length()+c.length()-0.1)
	var offset=acos(clampf((r*r+a.length_squared()-c.length_squared())/(2*r*a.length()),-1,1))
	angle(u,delta.angle()+sign_dir*offset-a.angle())
	angle(k,(target-pos(k)).angle()-c.angle())
	angle(end,0)
func _process(_dt):
	if frame>=103:return
	b.hip.position=pt.hip+Vector2(curve("hip"),curve("hip",2))
	b.hip.rotation=deg_to_rad(curve("hip",3))
	for key in ["waist","head","arm","elbow","hand","hair","robe","back","cuff"]:
		b[key].rotation=deg_to_rad(clampf(curve(key),-72 if key=="elbow" else -55,0 if key=="elbow" else 55))
	leg("rear","rk","boot",pt.boot,1.)
	leg("front","fk","foot",pt.foot+Vector2(curve("step"),curve("step",2)),-1.)
	var tip=to_local(sword.to_global(Vector2(rig.tip[0],rig.tip[1])-pt.hand))
	trail.push_front([pos("hand"),tip])
	if trail.size()>9:trail.pop_back()
	log_file.store_csv_line(PackedStringArray([frame,pos("hip").x,pos("hip").y,pos("foot").x,pos("foot").y,pos("boot").x,pos("boot").y,tip.distance_to(pos("hand"))]))
	log_file.flush()
	queue_redraw()
	layer.queue_redraw()
	frame+=1
func _draw():
	draw_line(Vector2(60,437),Vector2(576,461),Color(0.03,0.05,0.12,.26),14,true)
	for link in rig.fills:
		draw_line(pos(link[0]),pos(link[1]),Color("192336"),link[2],true)
func overlay():
	if mode=="rig":
		for id in b:
			var parent=rig.bones[id][0]
			if parent!="":layer.draw_line(pos(id),pos(parent),Color.CYAN,2)
			layer.draw_circle(pos(id),4,Color.ORANGE)
		layer.draw_line(trail[0][0],trail[0][1],Color.YELLOW,3)
	if mode=="fx":
		var gain=smoothstep(30.,42.,frame)*(1.-smoothstep(48.,69.,frame))
		for j in trail.size():
			var a=trail[j]
			layer.draw_line(a[0].lerp(a[1],.13),a[1],Color(1,.79,.33,gain*(.9 if j==0 else .16)),5 if j==0 else 16,true)
		for j in 48:
			var xy=Vector2(fposmod(302+j*253-frame*2.3,840),fposmod(j*89+frame*1.5,470))
			layer.draw_circle(xy,1+j%3,Color(1,.92,.79,.64))

