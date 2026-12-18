"""Vasa chapter 4, the test. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'heel_line', 'heel_ref', 'fadeplane'}   # allowed non-downloaded objects (look-file items)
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

licensed = {r['id'] for r in csv.DictReader(open(os.path.join(HERE, '..', '..', 'licenses.csv')))}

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
    bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, '..', '..', 'assets', asset, asset + '.gltf'))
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
words = json.load(open(os.path.join(HERE, 'words.json')))
def wt(i): return words[i]['start']          # start time of word i (see words.json)
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)          # STAND-IN for the Vasa
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_crate_01', (-3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
cannon_root, _ = place('cannon_01', (3.5, -8.5, PIER_TOP), rot_z=-90, ground=False)
DECK = 7.2
# thirty stand-in men (lanterns, captioned) running across the deck, y = -3 .. +3
men = []
RUN0, RUN1 = wt(14) - 0.5, wt(37)          # 'The ship rolls' ... 'stops the test' (run starts just before "run back and forth")
for i in range(30):
    x = -6 + (i % 10) * 1.9; z0 = 0.0
    root, _ = place('wooden_lantern_01', (x, -2.6, DECK), scale=3.0, rot_z=0, ground=False)
    men.append((root, x, i))

# ---- red accent: the heel line. Parented to the ship, so it shows the roll. The only red in the film ----
RED = mat(ACCENT, 0.4, emit=8)
def bar(name, y0, y1, z, mat_, bevel=0.06):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('POLY'); sp.points.add(1)
    sp.points[0].co = (0, y0, z, 1); sp.points[1].co = (0, y1, z, 1)
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(mat_); return o
heel = bar('heel_line', -16, 16, 20.0, RED, 0.12); heel.parent = ship_root; heel.hide_render = True
ref = bar('heel_ref', -16, 16, 21.92, mat((0.55, 0.55, 0.55, 1), 0.6), 0.05); ref.hide_render = True    # fixed grey level line
# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -20, 12)); rim = bpy.context.object
rim.data.energy = 4000; rim.data.size = 12; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))
bpy.ops.object.light_add(type='AREA', location=(0, 15, 7)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- camera + shots, cut on word start times ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
cx = cannon_root.location.x
# word indices: 0 Two, 6 Before, 14 At, 31 The(ship rolls), 35 The(admiral), 46 And, 56 That, 70 so... see SHOT_WORDS
SHOT_WORDS = [0, 6, 14, 29, 33, 40, 54, 66]   # first word of each shot: Two / Before / At / The ship / The admiral / And / That / so
END = wt(len(words)-1) + 1.0
starts = [wt(i) for i in SHOT_WORDS]
ends = [s - 1/FPS for s in starts[1:]] + [END]
SHOTS = [  # (cam0, cam1, tgt0, tgt1)
 ((-30, -26, 3.0), (-24, -22, 4.0), (2, 0, 8), (2, 0, 9)),                    # 1 Two gun decks, weight up high: low, looking up at the masts
 ((-26, -30, 9), (-18, -27, 8), (0, -2, 6), (0, -2, 6)),                      # 2 Before the Vasa sails ... tested: quay wide
 ((0, -9, 25), (3, -6, 23), (2, 0, 7.2), (2, 0, 7.2)),                          # 3 thirty men run: high over the deck
 ((-42, 0, 14), (-37, 0, 14), (0, 0, 14), (0, 0, 14)),                        # 4 the ship rolls: head-on, square to the roll
 ((12, -20, 7), (8, -18, 6.5), (2, 0, 5.5), (2, 0, 5.5)),                     # 5 admiral stops the test
 ((cx+0.6, -12, PIER_TOP+1.1), (cx+0.3, -11, PIER_TOP+1.0), (cx+10, -2, 7), (cx+14, 0, 7)),   # 6 the king pressing to get his ship to sea
 ((-24, -22, 7), (-18, -21, 6.5), (2, 0, 7), (2, 0, 7)),                      # 7 documented / disputed
 ((-22, -26, 6), (-20, -25, 5.5), (2, 0, 5), (2, 0, 4)),                      # 8 the pressure to sail was heavy
]
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
for (c0, c1, g0, g1), t0, t1 in zip(SHOTS, starts, ends):
    for fr, c, g in ((f(t0), c0, g0), (f(t1), c1, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if i % 2 == 0 else 'CONSTANT'; k.easing = 'EASE_IN_OUT'
def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
def smooth(obj):
    for fc in fcs(obj.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'

T_RUN0, T_ROLL0, T_STOP, T_ROLL_END = wt(14), wt(29), wt(37), wt(37) + 1.6
# the men: each runs across the beam and back, with their own phase, from "At the quayside" until the test is stopped
for root, x, i in men:
    ph = (i * 0.37) % 1.8; t = T_RUN0 + ph * 0.25
    key(root, 'location', f(T_RUN0 - 0.4), (x, -2.6 if i % 2 == 0 else 2.6, DECK))
    side = -1 if i % 2 == 0 else 1; k = 0
    while t < T_STOP:
        side = -side; key(root, 'location', f(t), (x + 0.15*math.sin(i), 2.6*side, DECK)); t += 1.15 + 0.1*(i % 3)
    key(root, 'location', f(T_STOP), (x + 0.15*math.sin(i), 2.6*side, DECK))
    key(root, 'location', f(T_STOP + 1.0), (x + 0.15*math.sin(i), 2.6*side, DECK))
    smooth(root)
# the ship rolls, alarmingly, with the men: growing swings from "The ship rolls" until the test is stopped; then it settles
rt = [(T_ROLL0 - 3.0, 0)] ; ang = [3, -7, 11, -15, 19, -22]
n = len(ang); span = T_STOP - T_ROLL0 + 0.2
for j, a in enumerate(ang): rt.append((T_ROLL0 - 0.6 + span*(j+1)/(n+1), a))
rt += [(T_STOP + 0.6, -6), (T_STOP + 1.8, 2.5), (T_STOP + 3.0, 0)]
for t, a in rt: key(ship_root, 'rotation_euler', f(max(t, 0)), (math.radians(a), 0, 0))
smooth(ship_root)
# red heel line (rides with the ship) and a grey fixed reference level: visible only while the ship rolls
heel.hide_render = False; ref.hide_render = False
key(heel, 'hide_render', f(T_ROLL0 - 0.5) - 1, True); key(heel, 'hide_render', f(T_ROLL0 - 0.5), False)
key(heel, 'hide_render', f(T_STOP + 3.0), False); key(heel, 'hide_render', f(T_STOP + 3.0) + 1, True)
key(ref, 'hide_render', f(T_ROLL0 - 0.5) - 1, True); key(ref, 'hide_render', f(T_ROLL0 - 0.5), False)
key(ref, 'hide_render', f(T_STOP + 3.0), False); key(ref, 'hide_render', f(T_STOP + 3.0) + 1, True)
for o in (heel, ref):
    for fc in fcs(o.animation_data.action):
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
# the red line only exists at all while it rolls; ref is a parentless fixed line at the mast height
sc.frame_start, sc.frame_end = 1, f(END)

if MODE == 'stills':
    mids = [(a + b) / 2 for a, b in zip(starts, ends)]
    mids[3] = wt(29) + 2.3     # a moment near the biggest heel
    for i, t in enumerate(mids):
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1}_{t:.1f}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
