"""Vasa chapter 5 - launch day. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))   # vasa/
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'route', 'route_end', 'heel_ref', 'heel_mast', 'fadeplane'}   # allowed non-downloaded objects (look-file items)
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

licensed = {r['id'] for r in csv.DictReader(open(os.path.join(ROOT, 'licenses.csv')))}
extra = os.path.join(HERE, 'licenses_extra.csv')
if os.path.exists(extra): licensed |= {r['id'] for r in csv.DictReader(open(extra))}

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
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'assets', asset, asset + '.gltf'))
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

# ---- the world
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)          # STAND-IN for the Vasa
SHIP_Z0 = ship_root.location.z
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z   # deck surface
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_crate_01', (-3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
place('wooden_crate_01', (-2.6, -9.0, PIER_TOP), rot_z=10, scale=1.6, ground=False)
place('wooden_bucket_01', (-4.6, -9.6, PIER_TOP), scale=1.2, ground=False)
# thirty lanterns (stand-ins for the thirty lives), 3 rows x 10, hidden until the last line
LAN_S = 2.0
lanterns = []
for r in range(3):
    for c in range(10):
        root, _ = place('wooden_lantern_01', (-9 + c*2.0, 16 + r*2.4, 0), scale=LAN_S, rot_z=(r*10+c*7) % 360)
        lanterns.append(root)

# ---- the red route: planned path from the quay to where she sank, the red in the film ----
def curve(name, pts, material, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
RED = mat(ACCENT, 0.4, emit=8)
SINK_X = 50.0
route = curve('route', [(-12, 0, 0.06), (0, 0, 0.06), (25, 0, 0.06), (SINK_X, 0, 0.06)], RED, 0.11)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.7, location=(SINK_X, 0, 0.5)); end = bpy.context.object; end.name = 'route_end'
end.data.materials.append(RED)

# ---- heel angle: red vertical reference + red line that tilts with the ship (ahead of the bow) ----
def bar(name, h, parent):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=h, location=(0, 0, 0), vertices=12)
    o = bpy.context.object; o.name = name; o.data.materials.append(RED)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=False)
    for v in o.data.vertices: v.co.z += h/2       # origin at the foot of the bar
    o.parent = parent; return o
follow = bpy.data.objects.new('follow', None); sc.collection.objects.link(follow)
HX = 23.0
heel_ref = bar('heel_ref', 24, follow); heel_ref.location = (HX, 0, 0)
heel_mast = bar('heel_mast', 24, ship_root); heel_mast.location = (HX, 0, -SHIP_Z0)   # foot on the floor, tilts with the ship about its root

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -20, 12)); rim = bpy.context.object
rim.data.energy = 4000; rim.data.size = 12; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))

bpy.ops.object.light_add(type='AREA', location=(0, 15, 7)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
for o in bpy.data.objects:
    if o.type == 'LIGHT': o.visible_camera = False; o.visible_glossy = False      # lights must not show up as bright blobs
# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
def smoothstep(u): u = max(0.0, min(1.0, u)); return u*u*(3-2*u)

# ---- ship motion: leaves the quay along the red route, heels, floods, rolls and sinks at the route end ----
SHIP = [(0, 0, 0), (14.0, 0, 0), (19.0, 8, 0), (24.1, 25, 0), (26.4, 35, 0), (29.4, 41, 0), (34.6, 46, -2.5), (36.6, 48, -6), (43.6, SINK_X, -3), (48.0, SINK_X, -5), (52.0, SINK_X, -6)]
for t, x, dz in SHIP:
    key(ship_root, 'location', f(t), (x, 0, SHIP_Z0 + dz)); key(follow, 'location', f(t), (x, 0, 0))
for t, a in ((26.3, 0), (27.7, 20), (29.3, 27), (34.6, 42), (36.6, 55), (43.6, 68), (52.0, 74)):   # heel (deg) about the long axis
    key(ship_root, 'rotation_euler', f(t), (math.radians(a), 0, 0))
def shipx(t):
    fc = [c for c in fcs(ship_root.animation_data.action) if c.data_path == 'location' and c.array_index == 0][0]
    return fc.evaluate(f(t))
# heel indicator only exists while she heels
for t, s in ((0, 0.0001), (26.2, 0.0001), (26.4, 1.0), (36.4, 1.0), (36.6, 0.0001)):
    for o in (heel_ref, heel_mast): key(o, 'scale', f(t), (s, s, s))
for o in (heel_ref, heel_mast):

    for fc in fcs(o.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
# thirty lanterns: appear on "thirty", then go out one by one
for i, l in enumerate(lanterns):
    a = f(47.2 + i*0.03)
    key(l, 'scale', f(0), (0.0001,)*3); key(l, 'scale', a, (0.0001,)*3); key(l, 'scale', a + 6, (LAN_S,)*3)
    b = f(48.9 + i*0.1)
    key(l, 'scale', b, (LAN_S,)*3); key(l, 'scale', b + 6, (0.0001,)*3)
    for fc in fcs(l.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'

# ---- camera + shots keyed to word start times (seconds, from words.json) ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
WORDS = json.load(open(os.path.join(HERE, 'words.json')))
def wstart(text, nth=0):
    return [w for w in WORDS if w['text'] == text][nth]['start']
T_END = 52.0
# (name, start word, camera start, camera end, target start, target end, rel)  rel=True: offsets relative to the ship
SHOTS = [
 ('quay',      0.0,                       (-26,-22,5.0), (-20,-19.5,4.6), (0,0,8), (1,0,8), False),
 ('hull',      wstart('A'),               (10,-24,5), (22,-20,7), (3,0,9), (3,0,10), False),
 ('pier',      wstart('People'),          (-9,-12.4,2.4), (-6,-11.8,2.3), (4,-3,4.5), (12,0,6), False),
 ('route',     wstart('For'),             (-8,-34,7), (-3,-32,8), (6,0,5), (6,0,5), True),
 ('gust',      wstart('Then'),            (-6,-17,2.5), (1,-14,4.5), (0,0,15), (0,0,19), True),
 ('heel',      wstart('She',1),           (38,-4,4), (36,-2,4), (16,0,8), (16,0,8), True),
 ('ports',     wstart('The',2),           (3,-16,8), (9,-14,8), (3,-2,3), (3,-2,3), True),
 ('flood',     wstart('The',3),           (-8,-29,4), (-1,-26,3.2), (0,0,3.5), (0,0,3), True),
 ('under',     wstart('Slowly,'),         (32,-24,7), (28,-20,5), (0,0,3), (0,0,2), True),
 ('mile',      wstart('Less'),            (24,-75,38), (26,-70,56), (24,0,0), (25,0,0), False),
 ('dark',      wstart('Many'),            (84,-30,4.0), (76,-24,3.5), (SINK_X,0,4), (SINK_X,0,3), False),
 ('thirty',    wstart('About'),           (-3,7.5,2.8), (-0.5,9.5,2.5), (0,19,1.0), (0,19,0.9), False),
]
bounds_t = [s[1] for s in SHOTS] + [T_END]
SHOT_TIMES = [(bounds_t[i], bounds_t[i+1]-1/FPS) for i in range(len(SHOTS))]
def lerp3(a, b, u): return tuple(a[i] + (b[i]-a[i])*u for i in range(3))
STEP = 3   # keyframe every 3 frames, eased by smoothstep (and the ship's own smooth motion)
for (name, ts, c0, c1, g0, g1, rel), (t0, t1) in zip(SHOTS, SHOT_TIMES):
    fa, fb = f(t0), f(t1)
    frames = list(range(fa, fb, STEP)) + [fb]
    for fr in frames:
        u = smoothstep((fr-fa)/max(1, fb-fa)); t = (fr-1)/FPS
        c = lerp3(c0, c1, u); g = lerp3(g0, g1, u)
        if rel:
            sx = shipx(t); c = (c[0]+sx, c[1], c[2]); g = (g[0]+sx, g[1], g[2])
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
    for ob in (cam, tgt):   # clean hold into every cut: the last key of a shot is constant
        pass
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        ends = {f(t1) for _, t1 in SHOT_TIMES}
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT' if int(round(k.co[0])) in ends else 'LINEAR'
sc.frame_start, sc.frame_end = 1, f(T_END)
print('SHOTS', [(s[0], round(a, 2), round(b, 2)) for s, (a, b) in zip(SHOTS, SHOT_TIMES)])
json.dump([(s[0], a, b) for s, (a, b) in zip(SHOTS, SHOT_TIMES)], open(os.path.join(OUT, 'shots.json'), 'w'))

if MODE == 'stills':
    for i, ((a, b), s) in enumerate(zip(SHOT_TIMES, SHOTS)):
        t = a + (b-a)*0.6
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}_{s[0]}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
