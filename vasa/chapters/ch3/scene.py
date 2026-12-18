"""Vasa chapter 3 - Weight up high. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'waterline', 'upper_band', 'upper_deck_bar'}   # allowed non-downloaded objects (look-file items)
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

ASSETS = os.path.join(HERE, '..', '..', 'assets')
licensed = {r['id'] for r in csv.DictReader(open(os.path.join(HERE, '..', '..', 'licenses.csv')))}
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
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, asset, asset + '.gltf'))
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
WL_Z, UB_Z = 1.0, 7.0                       # waterline height, top of the heavy upper structure (stand-in values)

def curve(name, pts, material, bevel, cyc=False):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for p, c in zip(sp.points, pts): p.co = (c[0], c[1], c[2], 1)
    sp.use_cyclic_u = cyc
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
RED = mat(ACCENT, 0.4, emit=2.5)
def ring(name, z, pad=1.0, bevel=0.16):
    x0, x1, y0 = -13.8-pad, 20.4+pad, 4.3+pad
    return curve(name, [(x0, -y0, z), (x1, -y0, z), (x1, y0, z), (x0, y0, z)], RED, bevel, True)
waterline = ring('waterline', WL_Z, 0.6, 0.12)
upper_band = ring('upper_band', UB_Z, 0.6, 0.16)
upper_band.parent = ship_root          # rides with the ship when she leans

# gun-row stage (single deck vs two decks), away from the ship
STG = (80, 0)
ROW_N, GAP = 7, 3.4
stage_objs = []
row1 = [place('cannon_01', (STG[0] + (i-(ROW_N-1)/2)*GAP, STG[1], 0), rot_z=180)[0] for i in range(ROW_N)]
UP_Z = 4.2
row2 = [place('cannon_01', (STG[0] + (i-(ROW_N-1)/2)*GAP, STG[1], UP_Z), rot_z=180, ground=False)[0] for i in range(ROW_N)]
for r in row2: r.location.z = UP_Z + 1.0
upper_deck = curve('upper_deck_bar', [(STG[0]-ROW_N*GAP/2-1, STG[1]-0.4, UP_Z-0.1), (STG[0]+ROW_N*GAP/2+1, STG[1]-0.4, UP_Z-0.1)], RED, 0.18)

# close-up cannon on a crate plinth
plinth = [place('cannon_01', (-70, 0, 0), rot_z=-90)[0], place('wooden_crate_01', (-73.0, 1.6, 0), scale=2.0, rot_z=20)[0], place('wooden_barrels_01', (-66.0, 3.5, 0), scale=0.9, rot_z=40)[0]]

# 64 cannon grid: 8 x 8 (the museum counts 64 aboard, eight ports empty)
GR = (0, 120); GS = 3.6
grid = []
for r in range(8):
    for c in range(8):
        root, _ = place('cannon_01', (GR[0]+(c-3.5)*GS, GR[1]+(r-3.5)*GS, 0), rot_z=180)
        grid.append(root)
EMPTY = grid[-8:]   # one row of eight goes dark

# the "little ballast" pile beside the keel (stand-in props)
pile = []
for i, (x, y, z, s) in enumerate(((-4, -8.6, 0, 1.3), (-2.2, -8.8, 0, 1.3), (-3.2, -8.4, 0.44, 1.3), (-8.0, -9.0, 0, 1.3), (6, -9.0, 0, 1.3))):
    pile.append(place('wooden_crate_01', (x, y, z), scale=s, rot_z=i*23, ground=True)[0])

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
bpy.ops.object.light_add(type='AREA', location=(-14, -30, 14)); rim = bpy.context.object
rim.data.energy = 5000; rim.data.size = 14; rim.rotation_euler = (math.radians(65), 0, math.radians(-35))
bpy.ops.object.light_add(type='AREA', location=(0, 25, 9)); lr = bpy.context.object; lr.data.energy = 3500; lr.data.size = 18; lr.rotation_euler = (math.radians(15), 0, 0)
for (lx, ly) in ((STG[0], -14), (-70, -14), (GR[0], GR[1]-26)):     # local fill over each staging area
    bpy.ops.object.light_add(type='AREA', location=(lx, ly, 12)); l = bpy.context.object
    l.data.energy = 9000; l.data.size = 16; l.rotation_euler = (math.radians(60), 0, 0)

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
report = {'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}
json.dump(report, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- camera + shots keyed to word start times (words.json) ----
W_ = json.load(open(os.path.join(HERE, 'words.json')))
def wt(i): return W_[i]['start']          # start time of word i
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
sx, sy = STG
END = W_[-1]['end'] + 0.8
# (word index where the shot starts, cam0, cam1, tgt0, tgt1)
SHOTS = [
 (0,   (-10, -44, 4), (-4, -34, 5.5), (3, 0, 9), (3, 0, 9)),                          # 1 "Now look at what that hull..."
 (10,  (sx-12, sy-9, 2.2), (sx+4, sy-8.5, 2.4), (sx-2, sy, 1.0), (sx+2, sy, 1.0)),      # 2 "Most warships... single deck"
 (22,  (sx+13, sy-12, 4.0), (sx+9, sy-14, 4.8), (sx, sy, 3.0), (sx, sy, 3.6)),        # 3 "The Vasa had two."
 (35,  (-24, -16, 1.5), (-14, -12, 2.2), (4, 0, 9), (4, 0, 11)),                      # 4 "gun ports... cut high"
 (43,  (-5, -46, 8), (-3, -42, 8.5), (3, 0, 9), (3, 0, 10)),                          # 5 "Every cannon is a weight"
 (63,  (-66.5, -9.5, 3.4), (-68.5, -7.5, 3.0), (-70, 0, 1.7), (-70, 0, 1.7)),         # 6 "main armament"
 (70,  (GR[0], GR[1]-30, 20), (GR[0], GR[1]-24, 26), (GR[0], GR[1]+2, 0), (GR[0], GR[1]+2, 0)),  # 7 sixty-four / eight empty
 (87,  (-22, -20, 3), (-20, -22, 4.5), (3, 0, 7), (3, 0, 14)),                        # 8 "All of that weight... up high"
 (95,  (-34, -36, 5), (-30, -40, 7), (3, 0, 14), (3, 0, 14)),                         # 9 masts, sails, wind
 (112, (28, -26, 6), (24, -30, 6.5), (3, 0, 9), (3, 0, 7)),                           # 10 "How well she leans back"
 (125, (-18, -14, 0.8), (-9, -12, 1.0), (0, 0, 1.4), (0, 0, 1.4)),                    # 11 "below the waterline"
 (134, (-1, -17, 2.6), (-5, -13, 2.2), (-3, -8.6, 0.8), (-3, -8.6, 0.8)),             # 12 "little room for ballast"
 (149, (-40, -22, 5), (-36, -26, 5), (3, 0, 6), (3, 0, 6)),                           # 13 "Ballast works the other way"
 (164, (-8, -36, 3), (-2, -30, 3.5), (3, 0, 5), (3, 0, 5)),                           # 14 "far too little"
 (171, (-22, -58, 16), (-14, -78, 22), (3, 0, 13), (3, 0, 12)),                       # 15 "Remember that shape"
]
CUTS = [wt(s[0]) for s in SHOTS]
CUTS[0] = 0.0
ENDS = CUTS[1:] + [END]
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
def smooth(obj, kind='SINE', ease='EASE_IN_OUT'):
    for fc in fcs(obj.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = kind; k.easing = ease
for (_, c0, c1, g0, g1), t0, t1 in zip(SHOTS, CUTS, ENDS):
    for fr, c, g in ((f(t0), c0, g0), (f(t1)-1, c1, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for k_i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if k_i % 2 == 0 else 'CONSTANT'   # eased move inside a shot, clean hold into the cut
            k.easing = 'EASE_IN_OUT'

def key(obj, prop, frame, val):
    setattr(obj, prop, val); obj.keyframe_insert(prop, frame=frame)
R = math.radians
# ship roll about her long axis, tied to words
roll = [(0.0, 0), (17.7, 0), (18.95, 7), (19.15, 7), (19.2, 0),               # tips over at "tip a ship over"
        (34.2, 0), (36.8, 9), (40.75, 9), (40.8, 0),                                # wind leans her over
        (48.5, 0), (48.56, 10), (50.2, 10), (52.8, 0),                              # ballast pulls her back
        (53.36, 0), (55.5, 5), (END, 6)]                                            # too little below
for t, d in roll: key(ship_root, 'rotation_euler', f(t), (R(d), 0, 0))
smooth(ship_root, 'SINE', 'EASE_IN_OUT')
# second gun row drops in on "two."
for r in row2:
    z = r.location.z
    key(r, 'location', f(wt(24)), (r.location.x, r.location.y, z + 12)); key(r, 'location', f(wt(25)+0.3), (r.location.x, r.location.y, z))
    smooth(r, 'SINE', 'EASE_IN')
# the 64 appear one by one on "sixty-four", then eight go dark on "eight"
for i, g in enumerate(grid):
    t = wt(74) + i*0.026
    key(g, 'scale', f(wt(70)), (0.0001,)*3); key(g, 'scale', f(t), (0.0001,)*3); key(g, 'scale', f(t)+5, (1, 1, 1))
    if g in EMPTY:
        t2 = wt(79) + 0.05*EMPTY.index(g)
        key(g, 'scale', f(t2), (1, 1, 1)); key(g, 'scale', f(t2)+8, (0.0001,)*3)
    smooth(g, 'SINE', 'EASE_IN_OUT')
# red only where it matters: show/hide with the words
def vis(obj, spans):
    obj.hide_render = True; obj.keyframe_insert('hide_render', frame=1)
    for t0, t1 in spans:
        obj.hide_render = False; obj.keyframe_insert('hide_render', frame=f(t0))
        obj.hide_render = True;  obj.keyframe_insert('hide_render', frame=f(t1))
    for fc in fcs(obj.animation_data.action):
        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
vis(upper_deck, [(wt(25), wt(35))])
vis(upper_band, [(wt(35), wt(43)), (wt(87), wt(125)), (wt(171), END+1)])
vis(waterline, [(wt(125), END+1)])
sc.frame_start, sc.frame_end = 1, f(END)

# speed: for an animation chunk, drop (hide from render) every group that is not on screen in that chunk
def hide_tree(root, hide=True):
    for o in [root] + list(root.children_recursive): o.hide_render = hide
def prune(t_lo, t_hi):
    def inside(a, b): return t_lo < b and t_hi > a
    for roots, (a, b) in ((row1 + row2 + [upper_deck], (wt(10), wt(35))), (plinth, (wt(63), wt(70))), (grid, (wt(70), wt(87)))):
        if not inside(a, b):
            for r in roots: hide_tree(r)
    if not (inside(0, wt(10)) or inside(wt(35), wt(63)) or inside(wt(87), END+1)):
        hide_tree(ship_root); [hide_tree(p) for p in pile]; waterline.hide_render = upper_band.hide_render = True

if MODE == 'stills':
    for i, (t0, t1) in enumerate(zip(CUTS, ENDS)):
        t = t0 + (t1-t0)*0.55
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'):
        sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
        prune((sc.frame_start-1)/FPS, (sc.frame_end-1)/FPS)
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
