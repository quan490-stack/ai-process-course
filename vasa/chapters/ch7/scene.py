"""Vasa chapter 7, Lost then found. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'route', 'search_line'}   # allowed non-downloaded objects (look-file items)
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

ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
licensed = {r['id'] for r in csv.DictReader(open(os.path.join(ROOT, 'licenses.csv')))}
EXTRA = os.path.join(HERE, 'licenses_extra.csv')
if os.path.exists(EXTRA): licensed |= {r['id'] for r in csv.DictReader(open(EXTRA))}
WORDS = json.load(open(os.path.join(HERE, 'words.json')))
def wt(i): return WORDS[i]['start']        # start time of word i (see words.json)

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
SHIP_CX = 3.3
PX = 150          # quayside props (pier, guns) stand apart from the wreck so the wreck is clean
pier_root, pier_objs = place('modular_wooden_pier', (PX, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z
cannons = []
for i, x in enumerate((2.0, 4.6, 7.2)):
    r, _ = place('cannon_01', (PX + x, -8.6, PIER_TOP), rot_z=-90 + i*6, ground=False); cannons.append(r)
place('wooden_barrels_01', (PX - 6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_crate_01', (PX - 3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
place('wooden_bucket_01', (PX - 4.6, -9.6, PIER_TOP), scale=1.2, ground=False)
boat, boat_objs = place('ship_pinnace', (-60, -60, 0), scale=0.35, rot_z=90)       # stand-in for the search boat
boat_z = boat.location.z

# ---- search lines (grey) on the harbour floor, and the one red line that reaches the wreck ----
def poly(name, pts, material, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for p, c in zip(sp.points, pts): p.co = (c[0], c[1], c[2], 1)
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
GREY = mat((0.55, 0.55, 0.57, 1), 0.5, emit=1.2)
RED = mat(ACCENT, 0.4, emit=5)
XL, XR, Y0, DY, N = -45, 45, -72, 13, 4
zz = []
for i in range(N):
    a, b = (XL, XR) if i % 2 == 0 else (XR, XL)
    zz += [(a, Y0 + i*DY, 0.06), (b, Y0 + i*DY, 0.06)]
search = poly('search_line', zz, GREY, 0.35)
route = poly('route', [(XL, Y0 + (N-1)*DY, 0.08), (-30, -20, 0.08), (-14, -8, 0.08), (0, -2, 0.08), (SHIP_CX, 0, 0.08)], RED, 0.22)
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

# ---- camera + shots keyed to word start times in words.json ----
def wi(text, nth=0):
    return [w['start'] for w in WORDS if w['text'] == text][nth]
END = 42.4
CUTS = [0.0, wi('In', 0), wi('The', 1), wi('For'), wi('Until'), wi('Anders'), wi('In', 1), wi('A'), wi('And'), wi('as'), END]
SINK = 10.0
json.dump(CUTS, open(os.path.join(OUT, 'cuts.json'), 'w'))
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
c1 = cannons[1].location
T = PIER_TOP
SHOTS = [  # (cam0, cam1, tgt0, tgt1), one per interval of CUTS
 ((c1.x-0.6, -12.2, T+1.0), (c1.x-0.2, -11.4, T+0.9), (c1.x, -8.6, T+0.7), (c1.x, -8.6, T+0.7)),              # 1 the guns came first
 ((PX-3, -13.5, T+1.8), (PX+6, -12.5, T+1.4), (PX+4, -8.6, T+0.6), (PX+5, -8.6, T+0.6)),                                  # 2 guns raised by divers
 ((-30, -40, 10), (-44, -52, 14), (SHIP_CX, 0, 10), (SHIP_CX, 0, 10)),                                         # 3 hull left behind, sinks from view
 ((-30, -22, 2.5), (-21, -24, 3.2), (SHIP_CX, 0, 5), (SHIP_CX, 0, 5)),                                         # 4 centuries in the mud
 ((-40, -138, 52), (-34, -126, 46), (-45, -85, 0), (-40, -80, 0)),                                                   # 5 one man began to look
 ((0, -128, 98), (0, -116, 90), (0, -54, 0), (0, -54, 0)),                                                      # 6 the search
 ((-52, -46, 17), (-24, -26, 10), (-24, -12, 2), (SHIP_CX, -1, 4)),                                            # 7 the red line reaches the wreck
 ((-12, -21, 5), (-5, -13, 5.6), (SHIP_CX, 0, 5), (SHIP_CX, 0, 5.5)),                                          # 8 down there since 1628
 ((-9, -27, 2.0), (-30, -42, 11), (SHIP_CX, 0, 4), (SHIP_CX, 0, 13)),                                          # 9 lifted back into the light
 ((-55, -62, 18), (-62, -70, 20), (SHIP_CX, 0, 10), (SHIP_CX, 0, 10)),                                         # 10 thousands watched
]
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
for i, (c0, c1_, g0, g1) in enumerate(SHOTS):
    a, b = CUTS[i], CUTS[i+1]
    for fr, c, g in ((f(a), c0, g0), (f(b)-2, c1_, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if i % 2 == 0 else 'CONSTANT'   # eased move inside a shot, clean hold into the cut
            k.easing = 'EASE_IN_OUT'
def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
def setinterp(obj, kind, ease='EASE_IN_OUT', prop=None):
    for fc in fcs(obj.animation_data.action):
        if prop and not fc.data_path.startswith(prop): continue
        for k in fc.keyframe_points: k.interpolation = kind; k.easing = ease
# hull: forgotten (sinks into the mud 6.96-10.8), lifted back out 33.2-39.6
z0 = ship_root.location.z
for t, z in ((0, 0), (CUTS[2], 0), (CUTS[3]-0.12, -SINK), (wi('And')+0.1, -SINK), (wi('light,')+0.0, 0)):
    key(ship_root, 'location', f(t), (ship_root.location.x, ship_root.location.y, z0 + z))
setinterp(ship_root, 'SINE')
# lights brighten as the hull comes back into the light
for t, e in ((0, 4000), (wi('And'), 4000), (wi('light,'), 9000)):
    rim.data.energy = e; rim.data.keyframe_insert('energy', frame=f(t))
# search line draws itself while the boat sails it; the red line draws itself and reaches the wreck on "confirmed"
def draw(o, t0, t1):
    cu = o.data
    for t, v in ((0, 0.0), (t0, 0.0), (t1, 1.0)):
        cu.bevel_factor_end = v; cu.keyframe_insert('bevel_factor_end', frame=f(t))
    for fc in fcs(cu.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'LINEAR'
T_S0, T_S1 = CUTS[5], CUTS[6] - 0.1
draw(search, T_S0, T_S1)
for t, h in ((0, False), (CUTS[6], True)):
    search.hide_render = h; search.keyframe_insert('hide_render', frame=f(t))
    for fc in fcs(search.animation_data.action):
        if fc.data_path == 'hide_render':
            for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
draw(route, CUTS[6] + 0.1, wi('confirmed'))
# search boat: arrives, then follows the search line (constant speed), then waits at the end
pts = [(XL - 55, Y0 - 40, boat_z)] + [(p[0], p[1], boat_z) for p in zz]
lens = [0] + [math.dist(pts[i][:2], pts[i+1][:2]) for i in range(len(pts)-1)]
tk = [0.0, CUTS[4]]; tk += [CUTS[4] + 0.0]  # placeholder
times = [0.0, CUTS[4], CUTS[5]]
arrive_t, line_len = CUTS[5], sum(lens[2:])
t = CUTS[5]; kf = [(0.0, pts[0], 0), (CUTS[4] - 0.5, pts[0], 0), (CUTS[5], pts[1], 0)]
for i in range(2, len(pts)):
    t += (lens[i] / line_len) * (T_S1 - T_S0)
    kf.append((t, pts[i], math.degrees(math.atan2(pts[i][1]-pts[i-1][1], pts[i][0]-pts[i-1][0])) + 90))
for t, p, rz in kf:
    boat.location = p; boat.keyframe_insert('location', frame=f(t))
    boat.rotation_euler = (0, 0, math.radians(rz or 90)); boat.keyframe_insert('rotation_euler', frame=f(t))
setinterp(boat, 'LINEAR')
for fc in fcs(boat.animation_data.action):
    if fc.data_path == 'rotation_euler':
        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
sc.frame_start, sc.frame_end = 1, f(END)

if MODE == 'stills':
    mids = [0.5, 4.5, 8.5, 12.8, 15.9, 21.0, 27.5, 31.5, 36.5, 41.2]
    for i, t in enumerate(mids):
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
