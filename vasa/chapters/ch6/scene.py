"""Vasa ch6 (the inquiry). Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__)); ASSETS = os.path.join(HERE, '..', '..', 'assets')
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'blame', 'dimlen', 'dimtick1', 'dimtick2', 'dimh', 'wline'}   # allowed non-downloaded objects (look-file items)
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

licensed = {r['id'] for fn in ('../../licenses.csv', 'licenses_extra.csv') for r in csv.DictReader(open(os.path.join(HERE, fn)))}
WORDS = json.load(open(os.path.join(HERE, 'words.json')))

def desaturate(obj, amount=0.15, dim=1.0):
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
                    hs.inputs['Saturation'].default_value = amount; hs.inputs['Value'].default_value = dim
                    nt.links.new(src, hs.inputs['Color']); nt.links.new(hs.outputs['Color'], inp)
                else:
                    c = list(inp.default_value); g = sum(c[:3]) / 3
                    inp.default_value = [(g + (x-g)*amount)*dim for x in c[:3]] + [1]

def bounds(objs):
    mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
    for o in objs:
        if o.type != 'MESH': continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3): mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
    return mn, mx

def place(asset, loc, rot_z=0, scale=1.0, ground=True, rot=(0,0,0), dim=1.0):
    """Import a Poly Haven glTF, parent it to a root empty, ground it at z=0, tag it."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, asset, asset + '.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(asset + '_root', None); sc.collection.objects.link(root)
    for o in new:
        if o.parent is None: o.parent = root
        o['asset_id'] = asset
        if o.type == 'MESH': desaturate(o, 0.15, dim)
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
bpy.ops.mesh.primitive_plane_add(size=600); fl = bpy.context.object; fl.name = 'floor'
fl.data.materials.append(mat((0.012, 0.012, 0.014, 1), rough=0.25))

def W(text, nth=1):
    """start time (s) of the nth word equal to `text` in the narration (case-sensitive, trailing punctuation ignored)."""
    k = 0
    for w in WORDS:
        if w['text'].strip('.,') == text:
            k += 1
            if k == nth: return w['start']
    raise KeyError(text)
VOICE_END = WORDS[-1]['end']; DUR = round(VOICE_END + 3.3, 2)

# ---- the ship (STAND-IN for the Vasa; hull bottom on the floor) ----
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0))
smn, smx = bounds(ship_objs)
# ---- the council room, far from the ship ----
RX = 160.0; TS = 2.0
table_root, _ = place('dining_table', (RX, 0, 0), scale=TS, dim=0.7)
def chair(x, y, face):   # face = rotation about z in degrees
    return place('painted_wooden_chair_01', (RX + x, y, 0), rot_z=face, scale=TS, dim=0.4)[0]
chair(-1.2, -2.5, CF := 180); chair(0.4, -2.5, 180)            # the two builders' chairs (their backs to us in shot 3)
for x in (-1.6, 0.0, 1.6): chair(x, 2.5, 0)                    # council side
empty_chair = chair(3.4, 0, 90)                                # the designer's empty chair, head of the table
for x in (-3.5, 3.5): place('wooden_bookshelf_worn', (RX + x, 7.5, 0), rot_z=180, scale=1.4, dim=0.6)
for x in (-1.2, 1.3): place('wooden_lantern_01', (RX + x, 0, 1.75), scale=2.0, ground=False)
bpy.ops.object.light_add(type='AREA', location=(RX, 0, 9)); rl = bpy.context.object; rl.data.energy = 1200; rl.data.size = 8
bpy.ops.object.light_add(type='AREA', location=(RX - 9, -9, 6)); rl2 = bpy.context.object; rl2.data.energy = 900; rl2.data.size = 8; rl2.rotation_euler = (math.radians(60), 0, math.radians(-40))

# ---- curves: the one red line (blame) and grey measuring lines ----
def curve(name, pts, material, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for p, c in zip(sp.points, pts): p.co = (*c, 1)
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
RED = mat(ACCENT, 0.4, emit=8); GREY = mat((0.7, 0.7, 0.72, 1), 0.5, emit=1.2)
blame = curve('blame', [(RX-0.4, -2.5, 0.07), (RX-0.4, -4.2, 0.07), (RX+1.0, -4.2, 0.07), (RX+1.0, 0, 0.07), (RX+2.5, 0, 0.07)], RED, 0.07)
WL = smn.z + 2.4
dimlen = curve('dimlen', [(smn.x, -7, 0.15), (smx.x, -7, 0.15)], GREY, 0.07)
tick1 = curve('dimtick1', [(smn.x, -7.8, 0.15), (smn.x, -6.2, 0.15)], GREY, 0.07)
tick2 = curve('dimtick2', [(smx.x, -7.8, 0.15), (smx.x, -6.2, 0.15)], GREY, 0.07)
wline = curve('wline', [(smn.x-3, -6, WL), (smx.x+3, -6, WL)], GREY, 0.06)
dimh = curve('dimh', [(smx.x+3, -6, WL), (smx.x+3, -6, smx.z)], GREY, 0.06)

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -30, 14)); rim = bpy.context.object
rim.data.energy = 6000; rim.data.size = 14; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))
bpy.ops.object.light_add(type='AREA', location=(0, 22, 10)); lr = bpy.context.object; lr.data.energy = 4500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- shots, cut on word starts (each shot ends one frame before the next word-start cut) ----
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
CUTS = [0.0, W('Someone'), W('The'), W('The', 2), W('So'), W('Blame'), W('In'), W('But'), W('The', 3), W('It'), W('And'), W('It', 2)]
ENDS = [c - 0.04 for c in CUTS[1:]] + [DUR]
R = lambda x, y, z: (RX + x, y, z)
cx = (smn.x + smx.x) / 2
CAMS = [  # (cam0, cam1, tgt0, tgt1)
 (R(-12, -14, 6), R(-9, -11.5, 5.5), R(0, 0, 1.5), R(0, 0, 1.5)),                  # 1 council room, wide
 ((-48, -40, 8), (-38, -38, 9), (cx, 0, 11), (cx, 0, 11)),                           # 2 the king's ship (stand-in)
 (R(-5, -8.5, 2.6), R(-3, -7.2, 2.4), R(-0.4, -2.5, 1.6), R(-0.4, -2.5, 1.6)),     # 3 the two builders' chairs
 ((-14, -42, 7), (22, -42, 7), (-6, 0, 9), (12, 0, 9)),                            # 4 built to the king's dimensions
 (R(-6.5, -3.5, 2.6), R(-5, -2.5, 2.4), R(3.3, 0, 1.3), R(3.3, 0, 1.3)),           # 5 the empty chair
 (R(-2, -11, 10), R(2, -9, 9.5), R(0.5, 0, 0.5), R(0.5, 0, 0.5)),                  # 6 blame lands: high wide
 (R(11, -12, 4), R(9, -11, 4), R(0, 0, 1.2), R(0, 0, 1.2)),                        # 7 nobody punished: line retracts
 ((50, -18, 10), (44, -30, 12), (cx, 0, 13), (cx, 0, 13)),                          # 8 design flaw
 ((cx, -78, 15), (cx, -70, 15), (cx, 0, 14), (cx, 0, 14)),                         # 9 tall and heavy above waterline
 ((-8, -26, 1.5), (8, -24, 1.8), (cx, 0, 4), (cx, 0, 4)),                          # 10 too little ballast
 ((-62, 0, 11), (-56, 0, 11), (cx, 0, 12), (cx, 0, 12)),                           # 11 stability test: rocking
 ((-62, -10, 11), (-76, -20, 14), (cx, 0, 12), (cx, 0, 12)),                        # 12 ignored; pull back
]
SHOTS = [(CUTS[i], ENDS[i], *CAMS[i]) for i in range(len(CAMS))]
json.dump([(round(a, 2), round(b, 2)) for a, b, *_ in SHOTS], open(os.path.join(OUT, 'shots.json'), 'w'))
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
# grey measuring lines show only in their own shot
def show(objs, t0, t1):
    for o in objs:
        key(o, 'hide_render', 1, True); key(o, 'hide_render', f(t0), False); key(o, 'hide_render', f(t1), True)
        for fc in fcs(o.animation_data.action):
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
show([dimlen, tick1, tick2], CUTS[3], ENDS[3]); show([wline, dimh], CUTS[8], ENDS[8])
# the red line is drawn from the builders' chairs to the empty chair as "Hybertsson" is said, then withdrawn at "punished"
cu = blame.data
t_h = W('Hybertsson'); t_p = W('punished')
key(cu, 'bevel_factor_end', 1, 0.0); key(cu, 'bevel_factor_end', f(t_h), 0.0); key(cu, 'bevel_factor_end', f(t_h + 2.4), 1.0)
key(cu, 'bevel_factor_start', 1, 0.0); key(cu, 'bevel_factor_start', f(t_p), 0.0); key(cu, 'bevel_factor_start', f(t_p + 0.9), 1.0)
for fc in fcs(cu.animation_data.action):
    for k in fc.keyframe_points: k.interpolation = 'SINE'; k.easing = 'EASE_IN_OUT'
# stability-test rocking (single axis, eased) from "stability" and a small lean that stays
t_s = W('stability')
rock = [(0, 0), (1.6, 7), (3.2, -5), (4.6, 6), (6.0, 3)]
for dt, deg in rock: key(ship_root, 'rotation_euler', f(t_s + dt), (math.radians(deg), 0, 0))
smooth(ship_root, 'SINE', 'EASE_IN_OUT')
sc.frame_start, sc.frame_end = 1, f(DUR) - 1

if MODE == 'stills':
    for i, (a, b, *_) in enumerate(SHOTS):
        t = a + (b - a) * 0.6
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
