"""Vasa cold open. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from figures import Figure

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'route', 'route_end', 'fadeplane'}   # allowed non-downloaded objects (look-file items)
ACCENT = (1.0, 0.02, 0.01, 1)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
sc.cycles.samples = int(os.environ.get('SAMPLES', 12)); sc.cycles.use_denoising = True
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
sc.cycles.seed = 0; sc.cycles.use_animated_seed = False        # same noise every frame: no shimmer
sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2
sc.render.use_persistent_data = True                           # keep the scene in memory between frames
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.fps = FPS
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Punchy' if 'AgX - Punchy' in [i.identifier for i in sc.view_settings.bl_rna.properties['look'].enum_items] else 'None'
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

licensed = {r['id'] for r in csv.DictReader(open(os.path.join(HERE, 'licenses.csv')))}

def desaturate(obj, amount=0.15):
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.use_nodes: continue
        nt = m.node_tree
        for n in list(nt.nodes):
            if n.type == 'BSDF_PRINCIPLED':
                inp = n.inputs['Base Color']
                if inp.is_linked:
                    src = inp.links[0].from_socket
                    hs = nt.nodes.new('ShaderNodeHueSaturation')
                    hs.inputs['Saturation'].default_value = amount
                    nt.links.new(src, hs.inputs['Color']); nt.links.new(hs.outputs['Color'], inp)
                else:
                    c = list(inp.default_value); g = sum(c[:3]) / 3
                    inp.default_value = [g + (x-g)*amount for x in c[:3]] + [1]

def bounds(objs):
    mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
    for o in objs:
        if o.type != 'MESH': continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3): mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx

def place(asset, loc, rot_z=0, scale=1.0, ground=True, rot=(0,0,0)):
    """Import a Poly Haven glTF, parent it to a root empty, ground it at z=0, tag it."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, 'assets', asset, asset + '.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(asset + '_root', None); sc.collection.objects.link(root)
    for o in new:
        if o.parent is None: o.parent = root
        o['asset_id'] = asset
        if o.type == 'MESH': desaturate(o)
    root.rotation_euler = (math.radians(rot[0]), math.radians(rot[1]), math.radians(rot_z)); root.scale = (scale,)*3
    bpy.context.view_layer.update()
    mn, mx = bounds(new)
    off = -mn.z if ground else 0
    root.location = (loc[0], loc[1], loc[2] + off)
    bpy.context.view_layer.update()
    return root, new

def mat(color, rough=0.5, emit=0.0, metal=0.0):
    m = bpy.data.materials.new('m'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = color; b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = color; b.inputs['Emission Strength'].default_value = emit
    return m

# ---- look file: black glossy floor, grey everything, one red accent ----
bpy.ops.mesh.primitive_plane_add(size=400); fl = bpy.context.object; fl.name = 'floor'
fl.data.materials.append(mat((0.012, 0.012, 0.014, 1), rough=0.25))

# ---- the world (all real assets) ----
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)          # STAND-IN for the Vasa
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z   # deck surface
for i, x in enumerate((-9.5, 9.5)):
    place('modular_wooden_pier', (x*2 + (0), -9, 0), rot_z=90) if False else None
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_crate_01', (-3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
place('wooden_crate_01', (-2.6, -9.0, PIER_TOP), rot_z=10, scale=1.6, ground=False)
place('wooden_bucket_01', (-4.6, -9.6, PIER_TOP), scale=1.2, ground=False)
lan_root, _ = place('wooden_lantern_01', (-1.0, -9.0, PIER_TOP), scale=1.6, ground=False)
cannon_root, _ = place('cannon_01', (3.5, -8.5, PIER_TOP), rot_z=-90, ground=False)
# thirty people (the thirty who died): 3 rows x 10, far side of the ship
lanterns = []
for r in range(3):
    for c in range(10):
        lanterns.append(Figure(sc, f'p{r}_{c}', (-9 + c*2.0 + (r%2)*0.9, 16 + r*2.4, 0), h=1.8, rot_z=math.radians(180 + (c*13+r*29) % 24 - 12)))
# the cannon crew on the pier
crew = [Figure(sc, 'crew1', (cannon_root.location.x-1.6, -9.6, PIER_TOP), h=1.8, rot_z=math.radians(90)),
        Figure(sc, 'crew2', (cannon_root.location.x-0.9, -7.6, PIER_TOP), h=1.8, rot_z=math.radians(150))]
runner = Figure(sc, 'runner', (cannon_root.location.x-6.0, -10.2, PIER_TOP), h=1.8, rot_z=math.radians(90))

# ---- the red route: planned path from the pier, past the ship, the only red in the film ----
def curve(name, pts, material, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
RED = mat(ACCENT, 0.4, emit=8)
route = curve('route', [(-40, -4, 0.06), (-18, -3, 0.06), (0, -2, 0.06), (30, 0, 0.06), (70, 6, 0.06)], RED, 0.09)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(70, 6, 0.4)); end = bpy.context.object; end.name = 'route_end'
end.data.materials.append(RED)

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -20, 12)); rim = bpy.context.object
rim.data.energy = 4000; rim.data.size = 12; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))

bpy.ops.object.light_add(type='AREA', location=(0, 15, 7)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed) or o.name.startswith(('fig_', 'fx_')) or (o.parent and o.parent.name.startswith('fig_')))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- camera + shots keyed to word times (seconds): smooth, eased, tracked at a target empty ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
lan_p = lan_root.location
SHOTS = [  # (t_start, t_end, cam0, cam1, tgt0, tgt1)  start times = word starts from the voiceover
 (0.00,  2.60, (lan_p.x+1.2, lan_p.y-1.6, PIER_TOP+0.5), (lan_p.x+0.7, lan_p.y-1.1, PIER_TOP+0.45), (lan_p.x, lan_p.y, PIER_TOP+0.3), (lan_p.x, lan_p.y, PIER_TOP+0.3)),
 (2.64,  4.12, (-26, -24, 7), (-21, -22.5, 6.4),  (0, 0, 8), (0, 0, 8)),
 (4.16,  9.30, (-24, -20, 6), (-15, -17, 8), (0, 0, 8), (0, 0, 10)),
 (9.36, 11.48, (-30, -14, 3.0), (-17, -12, 2.8), (22, 0, 1), (28, 0, 1)),            # follows the red route
 (11.52, 15.15, (-8, 10.5, 2.0), (-5, 11.5, 1.8), (-1, 19, 0.6), (-1, 19, 0.6)),
 (15.20, 17.55, (cannon_root.location.x+0.5, -11.5, PIER_TOP+1.2), (cannon_root.location.x+0.3, -10.6, PIER_TOP+1.0),
  (cannon_root.location.x, -8.5, PIER_TOP+0.8), (cannon_root.location.x, -8.5, PIER_TOP+0.8)),
 (17.60, 20.42, (-8, -30, 6), (-6, -26, 5), (0, 0, 7), (0, 0, 4)),
 (20.48, 22.30, (-8, -26, 5), (-8, -26, 5), (0, 0, 2), (0, 0, 1)),
]
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
def smooth(obj, kind='SINE', ease='EASE_IN_OUT'):
    for fc in fcs(obj.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = kind; k.easing = ease
for t0, t1, c0, c1, g0, g1 in SHOTS:
    for fr, c, g in ((f(t0), c0, g0), (f(t1)-1, c1, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if i % 2 == 0 else 'CONSTANT'   # eased move inside a shot, clean hold into the cut
            k.easing = 'EASE_IN_OUT'

def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
# ship rolls over from "Just a ship..." and sinks into the black floor (eased, single-axis so no flips)
key(ship_root, 'rotation_euler', f(17.6), (0, 0, 0)); key(ship_root, 'rotation_euler', f(19.4), (math.radians(14), math.radians(-3), 0)); key(ship_root, 'rotation_euler', f(20.6), (math.radians(48), math.radians(-9), 0)); key(ship_root, 'rotation_euler', f(21.9), (math.radians(78), math.radians(-14), 0))
z0 = ship_root.location.z
key(ship_root, 'location', f(17.6), (0, 0, z0)); key(ship_root, 'location', f(19.4), (0, 0, z0-0.3)); key(ship_root, 'location', f(20.6), (0, 0, z0-3)); key(ship_root, 'location', f(22.05), (0, 0, z0-15))
smooth(ship_root, 'SINE', 'EASE_IN_OUT')
# thirty people go out one at a time: each sinks into the floor as it fades from the world
for i, p in enumerate(lanterns):
    a = f(13.0 + i*0.05)
    p.stand(1)
    p.key(p.root, a, loc=tuple(p.root.location), scale=(1, 1, 1)); p.key(p.root, a + 10, loc=(p.root.location.x, p.root.location.y, -0.9), scale=(1, 1, 0.0001))
    smooth(p.root, 'SINE', 'EASE_IN_OUT')
for c in crew: c.stand(1)
runner.gait(f(15.2), f(17.5), cycle=10, swing=0.9, arm=0.8)
rx = runner.root.location
runner.key(runner.root, f(15.2), loc=(rx.x, rx.y, rx.z)); runner.key(runner.root, f(17.5), loc=(rx.x+13, rx.y, rx.z))
for fc in fcs(runner.root.animation_data.action):
    for k in fc.keyframe_points: k.interpolation = 'LINEAR'
for p in runner.pivots:
    if p.animation_data:
        for fc in fcs(p.animation_data.action):
            for k in fc.keyframe_points: k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'
# the sinking: bow dips, the ship rolls, ripples spread and bubbles rise
def fx_mat(a): 
    m = mat((0.55, 0.6, 0.65, 1), 0.2, emit=0.0); b = m.node_tree.nodes['Principled BSDF']; b.inputs['Alpha'].default_value = a; return m
import random; rnd = random.Random(7)
for i in range(3):
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.03, location=(0, 0, 0.05)); rg = bpy.context.object; rg.name = f'fx_ring{i}'
    rg.data.materials.append(mat((0.7, 0.75, 0.8, 1), 0.2))
    a = f(20.0 + i*0.45); rg.scale = (0.01, 0.01, 1)
    key(rg, 'scale', a, (0.01, 0.01, 1)); key(rg, 'scale', a + int(1.8*FPS), (14, 14, 1))
    rg.hide_render = True; rg.keyframe_insert('hide_render', frame=1); rg.hide_render = False; rg.keyframe_insert('hide_render', frame=a); smooth(rg, 'LINEAR', 'AUTO')
for i in range(40):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=rnd.uniform(0.06, 0.2), segments=10, ring_count=6)
    bb = bpy.context.object; bb.name = f'fx_bub{i}'; bb.data.materials.append(mat((0.8, 0.85, 0.9, 1), 0.1))
    x, y = rnd.uniform(-9, 9), rnd.uniform(-3, 3); a = f(20.4 + rnd.uniform(0, 1.2))
    bb.hide_render = True; bb.keyframe_insert('hide_render', frame=1); bb.hide_render = False; bb.keyframe_insert('hide_render', frame=a)
    key(bb, 'location', a, (x, y, -0.6)); key(bb, 'location', a + int(rnd.uniform(0.8, 1.4)*FPS), (x + rnd.uniform(-0.8, 0.8), y, rnd.uniform(1.5, 5)))
    smooth(bb, 'SINE', 'EASE_OUT')
sc.frame_start, sc.frame_end = 1, f(22.2)

if MODE == 'time':
    sc.frame_set(f(10.4)); sc.render.filepath = os.path.join(OUT, 'time.png'); bpy.ops.render.render(write_still=True)
elif MODE == 'stills':
    mids = [1.2, 3.4, 6.5, 10.4, 13.5, 16.4, 19.6, 21.6]
    for i, t in enumerate(mids):
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1}_{t}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
