"""Vasa chapter 2 (the builder who never saw it). Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'deckline1', 'deckline2'}   # allowed non-downloaded objects (look-file items)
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

licensed = set()
for _p in (os.path.join(HERE, '..', '..', 'licenses.csv'), os.path.join(HERE, 'licenses_extra.csv')):
    if os.path.exists(_p): licensed |= {r['id'] for r in csv.DictReader(open(_p))}
WORDS = json.load(open(os.path.join(HERE, 'words.json')))['words']
def ws(text, nth=0):
    """start time of the nth occurrence of a spoken word"""
    hits = [w['start'] for w in WORDS if w['text'].strip('.,') == text]
    return hits[nth]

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
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)          # STAND-IN for the Vasa
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_crate_01', (-3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
place('wooden_crate_01', (-2.6, -9.0, PIER_TOP), rot_z=10, scale=1.6, ground=False)
place('wooden_bucket_01', (-4.6, -9.6, PIER_TOP), scale=1.2, ground=False)
lanA, _ = place('wooden_lantern_01', (-1.0, -9.0, PIER_TOP), scale=1.6, ground=False)   # Hybertsson
lanB, _ = place('wooden_lantern_01', (1.2, -9.3, PIER_TOP), scale=1.6, ground=False)    # Hein Jacobsson
cannon_root, _ = place('cannon_01', (3.5, -8.5, PIER_TOP), rot_z=-90, ground=False)

RED = mat(ACCENT, 0.4, emit=3)
def deckline(name, z):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(2, -4.9, z)); o = bpy.context.object; o.name = name
    o.scale = (0.0001, 0.0001, 0.0001); o.data.materials.append(RED); return o
DECK_Z = (4.2, 5.9)    # tuned on stills: lower and upper gun deck level on the hull side
dl1 = deckline('deckline1', DECK_Z[0]); dl2 = deckline('deckline2', DECK_Z[1])

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -20, 12)); rim = bpy.context.object
rim.data.energy = 4000; rim.data.size = 12; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))
bpy.ops.object.light_add(type='AREA', location=(0, 15, 7)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
def lamp(root):
    bpy.ops.object.light_add(type='POINT', location=(root.location.x, root.location.y, PIER_TOP + 0.55)); l = bpy.context.object
    l.data.energy = 0; l.data.shadow_soft_size = 0.05; l.data.color = (1.0, 0.95, 0.9); return l
lampA, lampB = lamp(lanA), lamp(lanB)

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- camera + shots keyed to word start times from words.json ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
PT = PIER_TOP; A = lanA.location; B = lanB.location; CN = cannon_root.location
DUR = 61.6
CUTS = [0.0, ws('For'), ws('Nobody'), ws('He'), ws('The'), ws('His'), ws('Hybertsson', 2), ws('As'), ws('One'), ws('builder', 1) - 0.12, ws('unlike') - 0.3, DUR]
SHOTS = [  # (cam0, cam1, tgt0, tgt1) per shot; cut k runs CUTS[k]..CUTS[k+1]
 ((-46, -58, 5), (-38, -50, 5.5), (3, 0, 7), (3, 0, 7)),                                        # 1 every great ship...
 ((A.x+1.0, A.y-1.5, PT+0.45), (A.x+6, A.y-7, PT+3.0), (A.x, A.y, PT+0.4), (0, 0, 7)),          # 2 that person was Hybertsson (lantern, pulls back to ship)
 ((-8.5, -12.5, PT+1.1), (-3.0, -12.2, PT+1.2), (-5.5, -9, PT+0.5), (-3.2, -9.2, PT+0.6)),      # 3 nobody builds a ship alone
 ((A.x+0.8, A.y-1.5, PT+0.5), (A.x+0.5, A.y-1.15, PT+0.45), (A.x, A.y, PT+0.4), (A.x, A.y, PT+0.35)),   # 4 would never see her finished / died: lantern goes out
 ((CN.x+0.5, -11.5, PT+1.2), (CN.x+0.3, -10.6, PT+1.0), (CN.x, -8.5, PT+0.8), (CN.x, -8.5, PT+0.8)),   # 5 the work did not stop
 ((A.x+1.4, A.y-3.2, PT+0.9), (A.x+1.6, A.y-3.0, PT+0.8), (A.x, A.y, PT+0.4), (B.x, B.y, PT+0.4)),     # 6 Hein took over: second lantern lights
 ((-30, -22, 3.0), (-18, -20, 3.6), (0, 0, 5), (3, 0, 5.5)),                                    # 7 knew how to build warships
 ((-22, -26, 4.5), (-18, -24, 4.8), (2, 0, 4.5), (2, 0, 4.5)),                                  # 8 as far as the records show
 ((-20, -24, 8.0), (-13, -17, 7.0), (2, 0, 4.8), (2, 0, 4.8)),                                  # 9 one deck / two / Vasa the first (red decks)
 ((-10, -22, 4.0), (-4, -20, 6.0), (0, -8, 2.5), (1, -8, 2.5)),                                 # 10 a builder / a second builder
 ((-20, -34, 6), (-34, -52, 9), (0, 0, 8), (2, 0, 9)),                                          # 11 a ship unlike any ... no longer in his hands
]
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
for k, (c0, c1, g0, g1) in enumerate(SHOTS):
    for fr, c, g in ((f(CUTS[k]), c0, g0), (f(CUTS[k+1]) - 1, c1, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if i % 2 == 0 else 'CONSTANT'
            k.easing = 'EASE_IN_OUT'

def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
def ease(d):
    for fc in fcs(d.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'
LAMP_W = 40
# Hybertsson's lantern: lit from the start of his shots, goes out on "died"
key(lampA.data, 'energy', f(0), LAMP_W); key(lampA.data, 'energy', f(ws('died') - 0.15), LAMP_W); key(lampA.data, 'energy', f(ws('died') + 0.45), 0.0); ease(lampA.data)
# Hein's lantern: lights on "Hein"
key(lampB.data, 'energy', f(0), 0.0); key(lampB.data, 'energy', f(ws('Hein') - 0.1), 0.0); key(lampB.data, 'energy', f(ws('Hein') + 0.6), LAMP_W); ease(lampB.data)
# the only red: two gun decks, drawn on "One deck" and "Two" (shot 9)
for dl, t in ((dl1, ws('One')), (dl2, ws('Two'))):
    key(dl, 'scale', f(0), (0.0001, 0.0001, 0.0001)); key(dl, 'scale', f(t) - 1, (0.0001, 0.0001, 0.0001)); key(dl, 'scale', f(t), (0.001, 0.05, 0.10)); key(dl, 'scale', f(t + 0.9), (15.0, 0.05, 0.10)); ease(dl)
# lines are only visible during shot 9
for dl in (dl1, dl2):
    dl.hide_render = False
    key(dl, 'scale', f(CUTS[9]) - 1, (15.0, 0.05, 0.10)); key(dl, 'scale', f(CUTS[9]), (0.0001, 0.0001, 0.0001))
    dl.animation_data.action  # keep
    for fc in fcs(dl.animation_data.action):
        for k in fc.keyframe_points[-2:]: k.interpolation = 'CONSTANT'
sc.frame_start, sc.frame_end = 1, f(DUR) - 1

if MODE == 'stills':
    mids = []
    for k in range(len(SHOTS)):
        t0, t1 = CUTS[k], CUTS[k+1]; mids.append(round(t0 + 0.55*(t1 - t0), 2))
    if os.environ.get('STILL_T'): mids = [float(x) for x in os.environ['STILL_T'].split(',')]
    for i, t in enumerate(mids):
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}_{t}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
