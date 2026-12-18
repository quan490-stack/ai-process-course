"""Vasa chapter 8 - Saving the wood. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'peg_liquid', 'redline'}   # allowed non-downloaded objects (look-file items)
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

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))   # vasa/ : shared assets/ and licenses.csv
licensed = {r['id'] for r in csv.DictReader(open(os.path.join(ROOT, 'licenses.csv')))}
if os.path.exists(os.path.join(HERE, 'licenses_extra.csv')):
    licensed |= {r['id'] for r in csv.DictReader(open(os.path.join(HERE, 'licenses_extra.csv')))}
WORDS = json.load(open(os.path.join(HERE, 'words.json')))
OFF = 2.0   # seconds of lead-in before the voice starts
def wt(i): return OFF + WORDS[i]['start']          # start time of word i: cuts are keyed to these
def wi(text, nth=0):
    return [k for k, w in enumerate(WORDS) if w['text'].lower().strip('.,?') == text.lower()][nth]
END = OFF + WORDS[-1]['end'] + 8.0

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

# ---- the world (all real assets) ----
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)          # STAND-IN for the Vasa
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
BUCKET = (-1.2, -9.0)
buck_root, buck_objs = place('wooden_bucket_01', (BUCKET[0], BUCKET[1], PIER_TOP), scale=3.0, ground=False)
bmn, bmx = bounds(buck_objs)
# the treatment: a pale liquid rising inside the bucket (stand-in for PEG replacing the water)
bpy.ops.mesh.primitive_cylinder_add(radius=(bmx.x-bmn.x)*0.40, depth=0.02, location=(BUCKET[0], BUCKET[1], bmn.z+0.05))
liq = bpy.context.object; liq.name = 'peg_liquid'; liq.data.materials.append(mat((0.16, 0.14, 0.11, 1), rough=0.05))
LIQ_Z0, LIQ_Z1 = bmn.z + 0.12, bmn.z + (bmx.z-bmn.z)*0.70

# ---- the last red line: the only red in the film's final shot ----
RED = mat(ACCENT, 0.4, emit=8)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -26, 0.05)); rl = bpy.context.object; rl.name = 'redline'
rl.scale = (40, 0.22, 0.06); rl.data.materials.append(RED)

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -20, 12)); rim = bpy.context.object
rim.data.energy = 4000; rim.data.size = 12; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))
bpy.ops.object.light_add(type='AREA', location=(0, 15, 7)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
# museum light over the ship, fades up when the museum opens
bpy.ops.object.light_add(type='AREA', location=(0, -6, 26)); mus = bpy.context.object
mus.data.energy = 0; mus.data.size = 22; mus.data.color = (1.0, 0.95, 0.85)

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- camera + shots keyed to word start times ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
B = lambda x, y, z: (BUCKET[0] + x, BUCKET[1] + y, PIER_TOP + z)
GAP = 1/FPS
cuts = [0.0, wt(wi('more')), wt(wi('so')), wt(wi('treatment')), wt(wi('on')), wt(wi('ship')), wt(wi('so', 1)), wt(wi('now', 1)), END]
SHOTS = [  # (t_start, t_end, cam0, cam1, tgt0, tgt1)
 (cuts[0], cuts[1]-GAP, (-30, -26, 5), (-24, -24, 6.5), (2, 0, 7), (2, 0, 8)),
 (cuts[1], cuts[2]-GAP, (-12, -10, 2.2), (-2, -8.5, 2.6), (2, 0, 3.0), (6, 0, 3.2)),
 (cuts[2], cuts[3]-GAP, B(1.4, -2.6, 2.9), B(0.6, -1.7, 2.7), B(0, 0, 1.3), B(0, 0, 1.3)),
 (cuts[3], cuts[4]-GAP, (-30, -20, 4), (-27, -14, 4.5), (2, 0, 7), (2, 0, 7)),
 (cuts[4], cuts[5]-GAP, (22, -20, 3.5), (14, -16, 5), (4, 0, 7), (2, 0, 8)),
 (cuts[5], cuts[6]-GAP, (24, 2, 6), (21, 12, 8), (6, 0, 8), (4, 0, 9)),
 (cuts[6], cuts[7]-GAP, (-26, -24, 7), (-21, -22.5, 6.4), (0, 0, 8), (0, 0, 8)),
 (cuts[7], END, (-8, -40, 3.2), (-5, -38, 3.0), (0, -24, 1.6), (0, -24, 1.4)),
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
# PEG rises in the bucket over the "water replaced" shot
key(liq, 'location', f(cuts[2]), (BUCKET[0], BUCKET[1], LIQ_Z0)); key(liq, 'location', f(cuts[3]-0.3), (BUCKET[0], BUCKET[1], LIQ_Z1)); smooth(liq)
# "more than a decade": the sun sweeps across the ship
key(sun, 'rotation_euler', f(cuts[3]), (math.radians(58), 0, math.radians(35))); key(sun, 'rotation_euler', f(cuts[4]-0.1), (math.radians(58), 0, math.radians(-95))); smooth(sun)
# the museum opens: its light fades up
key(mus.data, 'energy', f(cuts[4]), 0.0); key(mus.data, 'energy', f(wt(wi('museum'))+0.4), 60000.0); smooth(mus.data)
# the last red line draws itself in on "Now you know."
key(rl, 'scale', f(cuts[7]), (0.0001, 0.22, 0.06)); key(rl, 'scale', f(cuts[7]+2.2), (40, 0.22, 0.06)); smooth(rl)
sc.frame_start, sc.frame_end = 1, f(END)

if MODE == 'stills':
    mids = [(s[0] + s[1])/2 for s in SHOTS]
    mids[2] = SHOTS[2][1] - 0.4; mids[4] = SHOTS[4][1] - 0.5; mids[7] = cuts[7] + 4.0
    for i, t in enumerate(mids):
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1}_{t:.1f}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
