"""Render a real 3D orthographic winter game scene offline in Blender/Cycles."""
import bpy, math, random, pathlib, sys, re
from mathutils import Vector
root,out=sys.argv[sys.argv.index("--")+1:]
root=pathlib.Path(root);rng=random.Random(2512)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
s=bpy.context.scene;s.render.engine="CYCLES";s.cycles.device="CPU";s.cycles.samples=12
s.cycles.use_denoising=True;s.cycles.adaptive_threshold=.08
s.render.threads_mode="FIXED";s.render.threads=4
s.render.resolution_x=3840;s.render.resolution_y=1620;s.render.resolution_percentage=100
s.render.film_transparent=True;s.render.image_settings.file_format="PNG";s.render.image_settings.color_mode="RGBA";s.render.filepath=out
s.view_settings.view_transform="Filmic"
s.world=bpy.data.worlds.new("Winter night");s.world.use_nodes=True
s.world.node_tree.nodes["Background"].inputs[0].default_value=(.19,.30,.57,1)
s.world.node_tree.nodes["Background"].inputs[1].default_value=.45
def mat(name,c,metal=0,rough=.45,em=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value=(*c,1);p.inputs["Metallic"].default_value=metal;p.inputs["Roughness"].default_value=rough
    if em:
        (p.inputs.get("Emission Color") or p.inputs.get("Emission")).default_value=(*c,1)
        p.inputs["Emission Strength"].default_value=em
    return m
snow=mat("Snow porcelain",(.74,.86,1),0,.36)
ice=mat("Glacial river",(.035,.25,.44),.32,.25)
stone=mat("Slate",(.12,.16,.27),0,.66)
wood=mat("Gingerbread",(.28,.085,.027))
trim=mat("Caramel timber",(.58,.25,.07))
roof=mat("Cranberry",(.24,.024,.045))
fir=mat("Fir",(.035,.21,.105))
gold=mat("Gold",(.94,.49,.055),.72,.25)
red=mat("Red enamel",(.65,.012,.033),.36,.23)
glass=mat("Warm windows",(1,.48,.055),0,.25,3)
warm=mat("Fairy lights",(1,.64,.18),0,.25,5)
mount=mat("Mountain blue",(.15,.24,.46),0,.65)
def assign(o,m):o.data.materials.append(m);return o
def box(name,loc,size,m,edge=.07):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);assign(o,m)
    if edge:
        mod=o.modifiers.new("Soft bevel","BEVEL");mod.width=edge;mod.segments=3
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o
def sphere(name,loc,r,m,scale=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=r,location=loc)
    o=bpy.context.object;o.name=name
    if scale:o.scale=scale
    assign(o,m)
    for p in o.data.polygons:p.use_smooth=True
    return o
def cone(name,loc,r1,r2,h,m,verts=12):
    bpy.ops.mesh.primitive_cone_add(vertices=verts,radius1=r1,radius2=r2,depth=h,location=loc);o=bpy.context.object;o.name=name;return assign(o,m)
def area(name,loc,target,power,c,size):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.color=c;d.shape="DISK";d.size=size
    o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()
def point(loc,power):
    d=bpy.data.lights.new("Lantern glow","POINT");d.energy=power;d.color=(1,.55,.19);d.shadow_soft_size=.6
    o=bpy.data.objects.new("Lantern glow",d);s.collection.objects.link(o);o.location=loc
# Reusable actual game assets: one imported mesh collection per model.
def key(x):return re.sub(r"[^a-z0-9]","",x.lower())
models={key(p.stem):p for p in sorted(root.rglob("*.gltf"))};models.update({key(p.stem):p for p in sorted(root.rglob("*.glb"))})
lib={};used=set()
def asset(names,x,y,z,h,angle=0):
    k=next((key(n) for n in names if key(n) in models),None)
    if not k:return False
    if k not in lib:
        before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=str(models[k]));objs=set(bpy.data.objects)-before
        bpy.context.view_layer.update()
        corners=[o.matrix_world@Vector(v) for o in objs if o.type=="MESH" for v in o.bound_box]
        if not corners:raise RuntimeError("Empty model "+k)
        lo=Vector(tuple(min(v[j] for v in corners) for j in range(3)));hi=Vector(tuple(max(v[j] for v in corners) for j in range(3)))
        col=bpy.data.collections.new("Game sprite "+k);col.instance_offset=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
        for o in objs:
            for c in list(o.users_collection):c.objects.unlink(o)
            col.objects.link(o)
        lib[k]=(col,max(.01,hi.z-lo.z))
    col,height=lib[k];o=bpy.data.objects.new("Instance "+k,None);s.collection.objects.link(o)
    o.instance_type="COLLECTION";o.instance_collection=col;o.location=(x,y,z);o.scale=(h/height,)*3;o.rotation_euler.z=angle;used.add(k);return True
def drift(x,y,z,sx,sy,sz):sphere("Snow drift",(x,y,z),1,snow,(sx,sy,sz))
box("Snow valley",(0,8,-.78),(60,46,1.4),snow,.12)
for x,y,sx,sy,sz in [(-16,6,10,7,1.2),(16,8,11,7,1.4),(-6,18,12,6,1.1),(14,19,11,8,1.5)]:drift(x,y,-.45,sx,sy,sz)
# Irregular faceted mountain mesh with separate snow-cap material.
def mountain(x,y,h,w):
    N=9;vs=[];fs=[]
    for z,r in [(0,w),(.52*h,.59*w),(.82*h,.23*w)]:
        for j in range(N):
            a=2*math.pi*j/N;rr=r*rng.uniform(.8,1.12);vs.append((x+math.cos(a)*rr,y+math.sin(a)*rr,z+rng.uniform(-.12,.12)))
    vs.append((x+.35,y,h))
    for l in range(2):
        for j in range(N):
            k=(j+1)%N;fs.extend([(l*N+j,l*N+k,(l+1)*N+j),(l*N+k,(l+1)*N+k,(l+1)*N+j)])
    for j in range(N):fs.append((2*N+j,2*N+(j+1)%N,3*N))
    mesh=bpy.data.meshes.new("Mountain");mesh.from_pydata(vs,[],fs);mesh.update()
    o=bpy.data.objects.new("Peak",mesh);s.collection.objects.link(o);o.data.materials.append(mount);o.data.materials.append(snow)
    for p in mesh.polygons:p.material_index=1 if p.index>=N*2 else 0
for j in range(10):mountain(-27+j*6.1,23+rng.uniform(-1,3),rng.uniform(6,12),rng.uniform(4.8,7))
def tree(x,y,z,h,decor=False):
    if asset(["tree-decorated-snow","tree-decorated"] if decor else ["tree-snow-a","tree-snow-b","tree-snow-c","tree"],x,y,z,h,rng.uniform(-.5,.5)):return
    cone("Trunk",(x,y,z+h*.22),h*.07,h*.05,h*.44,wood)
    for k in range(4):
        w=h*(.26-k*.045);zz=z+h*(.28+k*.16)
        cone("Pine",(x,y,zz),w,w*.1,h*.38,fir);cone("Snow",(x,y,zz+h*.05),w*.88,w*.08,h*.31,snow)
for j in range(43):tree(rng.uniform(-24,24),rng.uniform(14,24),.12,rng.uniform(1.2,3))
for x,y,h in [(-19,3,5.4),(-13,8,4),(-8,12,3.6),(19,5,5.2),(13,10,4.7),(8,13,3),(-20,-2,4.9),(20,-1,5.2)]:tree(x,y,.05,h,True)
def cabin(x,y,k):
    z=.12;w=3.4*k;dep=2.8*k;h=2.6*k;front=y-dep/2-.06*k
    box("Foundation",(x,y,z+.15*k),(w+.25*k,dep+.25*k,.3*k),stone)
    box("Timber cabin",(x,y,z+.35*k+h/2),(w,dep,h),wood,.12*k)
    for side in [-1,1]:
        o=box("Roof",(x+side*w*.27,y,z+h+.64*k),(w*.66,dep+.6*k,.22*k),roof,.07*k);o.rotation_euler.y=side*.60
        o=box("Roof snow",(x+side*w*.27,y,z+h+.81*k),(w*.69,dep+.68*k,.23*k),snow,.1*k);o.rotation_euler.y=side*.60
    for j in range(7):box("Wood seam",(x,front,z+.55*k+j*.29*k),(w,.035*k,.035*k),trim,.006)
    box("Door",(x,front-.03*k,z+.94*k),(.65*k,.15*k,1.6*k),roof,.05*k)
    for wx in [-1.06,1.06]:
        xx=x+wx*k;zz=z+1.63*k
        box("Window frame",(xx,front-.07*k,zz),(.76*k,.17*k,.88*k),trim,.07*k)
        box("Window light",(xx,front-.17*k,zz),(.56*k,.07*k,.65*k),glass,.06*k)
        box("Mullion",(xx,front-.24*k,zz),(.055*k,.06*k,.72*k),wood,.01)
        box("Mullion",(xx,front-.24*k,zz),(.63*k,.06*k,.055*k),wood,.01)
        box("Snow sill",(xx,front-.25*k,zz-.43*k),(.85*k,.28*k,.13*k),snow,.06)
    box("Chimney",(x+w*.26,y+.48*k,z+h+1.13*k),(.48*k,.52*k,1.2*k),stone,.04)
    box("Chimney snow",(x+w*.26,y+.48*k,z+h+1.77*k),(.63*k,.64*k,.16*k),snow,.07)
    for side in [-1,1]:
        for j in range(7):
            t=j/6;sphere("Fairy light",(x+side*w*.53*(1-t),front-.24*k,z+h+.04*k+t*1.12*k),.055*k,warm)
    point((x,front-.9*k,z+1.5*k),90*k)
for x,y,k in [(-14.9,4.7,1.3),(-9.8,9,.82),(15,6.2,1.2),(10,12,.76),(-19,12,.68),(20,14,.64)]:cabin(x,y,k)
box("Frozen river",(5.5,-.9,.01),(10.5,18,.10),ice,.04)
for j in range(18):
    yy=-7+j*.8;xx=-1.9+math.sin(j*.19)*1.5;box("Cobble",(xx,yy,.09),(1.6,.62,.16),stone,.07)
    if j%3==0:drift(xx-1,yy,.02,.7,.65,.24)
for j in range(11):
    x=1.7+j*.62;z=.36+.86*math.sin(j*math.pi/10);box("Bridge",(x,2,z),(.65,2.05,.25),stone,.06)
    for sy in [-1,1]:
        box("Rail",(x,2+sy*1.06,z+.35),(.66,.18,.25),trim,.055);box("Rail snow",(x,2+sy*1.06,z+.52),(.65,.22,.10),snow,.04)
def lamp(x,y,z=0,h=2):
    cone("Post",(x,y,z+h*.4),.13,.085,h*.8,trim)
    box("Lantern",(x,y,z+h*.86),(.38,.38,.48),glass,.055)
    cone("Lantern roof",(x,y,z+h*1.04),.31,.045,.26,wood,4);sphere("Finial",(x,y,z+h*1.14),.07,gold);point((x,y-.15,z+h*.86),32)
for x,y,z in [(-5,-5,.05),(-2,-1,.05),(-7,5,.05),(2,2,1),(7.5,2,1),(13,1,.05),(18,-4,.05)]:lamp(x,y,z)
sphere("Red ornament",(-17,-5.2,2),2.1,red);cone("Gold cap",(-17,-5.2,4.20),.54,.54,.42,gold,24)
bpy.ops.mesh.primitive_torus_add(major_radius=.39,minor_radius=.08,location=(-17,-5.2,4.65),rotation=(math.pi/2,0,0));assign(bpy.context.object,gold)
for k in [-.62,-.28,.10,.48]:
    bpy.ops.mesh.primitive_torus_add(major_radius=2.1*math.sqrt(1-k*k),minor_radius=.036,location=(-17,-5.2,2+k*2.1));assign(bpy.context.object,gold)
for j in range(9):
    a=j*2*math.pi/9;sphere("Snow on bauble",(-17+.85*math.cos(a),-5.2+.85*math.sin(a),3.92),.46,snow,(1,1,.35))
for x,y,h,angle,names in [(15.5,-4.3,2.7,.24,["present-a-cube","present-b-cube"]),(18,-5.6,1.8,-.2,["present-b-cube","present-a-cube"]),(12.7,-5.5,1.3,.2,["present-a-rectangle","present-b-rectangle"])]:
    if not asset(names,x,y,0,h,angle):
        box("Gift",(x,y,h/2),(h,h*.8,h),red,.13);box("Ribbon",(x,y,h*.5),(h*.15,h*.82,h*1.02),gold,.02)
asset(["snowman-hat","snowman"],-8.5,1.5,0,2.5,.3)
asset(["sled","sled-long"],8.6,-4.8,0,1,-.4)
asset(["train-locomotive"],-11,-5.5,0,1.35,.4)
asset(["train-wagon","train-wagon-logs"],-13.1,-5.5,0,1.1,.4)
for j in range(22):drift(rng.choice([-1,1])*rng.uniform(7,23),rng.uniform(-8,1),-.08,rng.uniform(.5,1.8),rng.uniform(.5,1.3),rng.uniform(.2,.65))
if len(used)<3:raise RuntimeError("Missing expected holiday models: "+str(sorted(models)))
print("Kenney game models:",sorted(used),flush=True)
area("Warm key",(-11,-14,16),(0,6,1),3900,(1,.68,.38),12)
area("Blue moon rim",(11,14,16),(0,0,1),5200,(.31,.53,1),14)
area("Soft front",(0,-22,10),(0,6,2),2100,(.65,.76,1),16)
camdata=bpy.data.cameras.new("Game camera");camdata.type="ORTHO";camdata.ortho_scale=45
cam=bpy.data.objects.new("Game camera",camdata);s.collection.objects.link(cam);s.camera=cam;cam.location=(0,-34,15);cam.rotation_euler=(Vector((0,7,4.5))-cam.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.render.render(write_still=True)
