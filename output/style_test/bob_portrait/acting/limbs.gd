extends RefCounted

# Texture space attachment points, clockwise around the visible surfaces.
const CONTOURS = {
# Separate boot meshes allow one foot to pass behind the other.
21:[399,866,419,858,421,861,420,872,423,879,431,885,444,886,446,890,445,895,439,898,395,898,395,890,397,881],
22:[399,866,419,858,421,861,420,872,423,879,431,885,444,886,446,890,445,895,439,898,395,898,395,890,397,881],
1:[163,801,184,776,211,747,262,713,244,685,243,674,299,605,312,565,205,610,219,508,289,477,317,464,329,432,353,421,381,426,400,432,406,450,396,477,405,492,430,502,442,554,461,642,454,672,442,682,458,840,445,848,450,865,429,876,385,886,335,887,294,894,261,888,245,868,216,872,198,861,182,832,200,812,176,813],
3:[0,846,109,755,108,687,125,652,175,615,246,586,357,556,422,581,466,595,517,594,541,607,609,604,630,614,653,571,675,552,695,548,717,544,756,547,790,560,794,538,822,533,887,533,921,536,926,540,929,578,917,613,895,634,896,646,886,651,879,664,860,674,846,688,822,699,809,713,778,728,739,737,710,752,683,754,652,746,630,796,610,844,583,874,501,885,293,911,272,941,0,941],
8:[635,413,674,391,721,360,760,326,797,333,840,321,894,325,933,329,967,343,982,348,1032,348,1043,353,1048,368,1056,368,1055,349,1060,341,1071,337,1078,350,1081,359,1612,245,1661,241,1616,262,1085,389,1088,410,1083,417,1073,418,1061,395,1053,398,1046,413,1033,414,1020,418,1008,416,995,420,977,413,952,419,939,421,919,411,889,456,850,499,825,526,785,551,755,558,718,586,701,610,686,624,664,619,658,606,660,569,685,514,682,459],
12:[294,679,303,665,304,648,318,641,336,641,350,652,361,678,369,682,377,672,395,675,435,705,455,732,481,740,483,724,503,730,512,716,528,708,544,715,553,736,564,741,574,748,590,755,596,763,592,773,625,790,650,800,682,807,741,853,811,941,565,941,499,919,432,897,388,870,373,846,328,814,310,782,296,726]
}
var actors={}
var rigid_foot := false
func build(parent: Node3D, images: Dictionary):
	for id in CONTOURS:
		rigid_foot = id in [21,22]
		var coords: Array=CONTOURS[id]
		var border=PackedVector2Array()
		for j in range(0,coords.size(),2):
			border.append(Vector2(coords[j], coords[j+1]))
		var tri=Geometry2D.triangulate_polygon(border)
		assert(tri.size()>0)
		var surface=SurfaceTool.new()
		surface.begin(Mesh.PRIMITIVE_TRIANGLES)
		for k in range(0,tri.size(),3):
			add_patch(surface,border[tri[k]],border[tri[k+1]],border[tri[k+2]],0)
		var part=MeshInstance3D.new()
		part.mesh=surface.commit()
		var mat=ShaderMaterial.new()
		mat.shader=load("res://limb.gdshader")
		mat.set_shader_parameter("id",id)
		mat.set_shader_parameter("art",images[{1:"tree",21:"tree",22:"tree",3:"memory",8:"cast",12:"silver"}[id]])
		if id in [21,22]:
			mat.render_priority=-1 if id==21 else -2
		part.material_override=mat
		part.custom_aabb=AABB(Vector3(-400,-1500,-400),Vector3(2600,2400,2200))
		parent.add_child(part)
		actors[id]=part

func add_patch(surface:SurfaceTool,a:Vector2,b:Vector2,c:Vector2,level:int):
	# Equal edge subdivision prevents cracks along moving mesh boundaries.
	if level < (3 if rigid_foot else 4):
		var ab=(a+b)*.5
		var ac=(a+c)*.5
		var bc=(b+c)*.5
		add_patch(surface,a,ab,ac,level+1)
		add_patch(surface,ab,b,bc,level+1)
		add_patch(surface,ac,bc,c,level+1)
		add_patch(surface,ab,bc,ac,level+1)
		return
	for point in [a,b,c]:
		surface.set_uv(point/Vector2(1672,941))
		surface.add_vertex(Vector3(point.x,-point.y,0))

func pose(shot:int,t:float):
	for id in actors:
		var node=actors[id]
		node.visible=id==shot or (shot==1 and id in [21,22])
		if node.visible:
			node.material_override.set_shader_parameter("t",t)
