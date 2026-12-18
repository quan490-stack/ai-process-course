"""Vasa chapter 1 - The king's ship. Usage: python scene.py -- <outdir> <stills|anim>
Every mesh must come from a logged asset (licenses.csv) or be on the PROCEDURAL whitelist,
otherwise the audit fails and nothing renders."""
import bpy, bmesh, math, sys, os, csv, json
from mathutils import Vector

OUT, MODE = sys.argv[sys.argv.index('--')+1:][:2]
HERE = os.path.dirname(os.path.abspath(__file__))
FPS = int(os.environ.get('FPS', 24))
W, H = (640, 360) if MODE == 'stills' else (int(os.environ.get('RW', 960)), int(os.environ.get('RH', 540)))
PROCEDURAL = {'floor', 'route', 'route_end'}   # allowed non-downloaded objects (look-file items)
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
if os.path.exists(os.path.join(HERE, 'licenses_extra.csv')):
    licensed |= {r['id'] for r in csv.DictReader(open(os.path.join(HERE, 'licenses_extra.csv')))}
WORDS = json.load(open(os.path.join(HERE, 'words.json')))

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
bpy.ops.mesh.primitive_plane_add(size=600); fl = bpy.context.object; fl.name = 'floor'
fl.data.materials.append(mat((0.012, 0.012, 0.014, 1), rough=0.25))

# ---- world (all real Poly Haven assets). Large ship = captioned stand-in for the Vasa, long axis = x ----
ship_root, ship_objs = place('dutch_ship_large_01', (0, 0, 0), rot_z=0)
# small coastal boats (pinnaces) = Sweden's modest fleet. One alone far left, a row of five far front.
lone_root, _ = place('ship_pinnace', (-90, 70, 0), rot_z=90, scale=0.4)
fleet = [place('ship_pinnace', (-30 + i*14, -70, 0), rot_z=90 + (i*3 % 7), scale=0.4)[0] for i in range(5)]
# the shipyard: pier, barrels, crates, bucket, lantern, cannon (same props as the cold open)
pier_root, pier_objs = place('modular_wooden_pier', (0, -9, 0), rot_z=90)
PIER_TOP = bounds([o for o in pier_objs if o.name.endswith('planks')])[1].z
place('wooden_barrels_01', (-6, -8.2, PIER_TOP), rot_z=20, ground=False)
place('wooden_barrels_01', (-7.6, -9.4, PIER_TOP), rot_z=70, ground=False)
place('wooden_crate_01', (-3.2, -9.4, PIER_TOP), rot_z=35, scale=1.6, ground=False)
place('wooden_crate_01', (-2.6, -9.0, PIER_TOP), rot_z=10, scale=1.6, ground=False)
place('wooden_crate_01', (-2.9, -9.2, PIER_TOP+1.6), rot_z=55, scale=1.6, ground=False)
place('wooden_bucket_01', (-4.6, -9.6, PIER_TOP), scale=1.2, ground=False)
place('wooden_lantern_01', (-1.0, -9.0, PIER_TOP), scale=1.6, ground=False)
place('cannon_01', (3.5, -8.5, PIER_TOP), rot_z=-90, ground=False)

# ---- the red route: the king's ambition, the only red in the film ----
def curve(name, pts, material, bevel):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = bevel
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts)-1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(material); return o
RED = mat(ACCENT, 0.4, emit=8)
route = curve('route', [(-120, -34, 0.06), (-60, -26, 0.06), (0, -22, 0.06), (60, -26, 0.06), (130, -38, 0.06)], RED, 0.14)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.9, location=(130, -38, 0.6)); end = bpy.context.object; end.name = 'route_end'
end.data.materials.append(RED)

# ---- lights ----
bpy.ops.object.light_add(type='SUN'); sun = bpy.context.object
sun.data.energy = 2.2; sun.data.color = (0.8, 0.85, 1.0); sun.rotation_euler = (math.radians(58), 0, math.radians(35))
for loc, e, sz in (((-14, -20, 12), 4000, 12), ((0, 15, 7), 3500, 18), ((-60, -75, 30), 9000, 40), ((-90, 40, 25), 9000, 30)):
    bpy.ops.object.light_add(type='AREA', location=loc); L = bpy.context.object
    L.data.energy = e; L.data.size = sz; L.rotation_euler = (math.radians(55), 0, math.radians(-30))

# ---- audit: every mesh must have a source ----
bad = [o.name for o in bpy.data.objects if o.type in ('MESH', 'CURVE') and not (
    (o.get('asset_id') in licensed) or o.name in PROCEDURAL or (o.parent and o.parent.get('asset_id') in licensed))]
json.dump({'assets': sorted(licensed), 'procedural_allowed': sorted(PROCEDURAL), 'unsourced': bad}, open(os.path.join(OUT, 'audit.json'), 'w'), indent=1)
if bad:
    print('AUDIT FAILED', bad); sys.exit(1)
print('AUDIT OK')

# ---- shot times come from the voiceover: start of a named word (nth occurrence) ----
def wt(text, n=0):
    hits = [w['start'] for w in WORDS if w['text'].strip('.,:') == text]
    return hits[n]
T = {
 'sixteen': WORDS[0]['start'], 'king': wt('King'), 'to': wt('To'), 'flagship': [w['start'] for w in WORDS if w['text'].startswith('flagship')][0], 'vessel': wt('vessel'),
 'she': wt('She', 0), 'in': wt('In'), 'oak': wt('Oak'), 'it': wt('It'), 'two': wt('Two'), 'she2': wt('She', 1),
}
END = WORDS[-1]['end'] + 2.4
# (t_start, t_end, cam0, cam1, tgt0, tgt1); every cut lands on a word start; each shot ends 1 frame before the next
cuts = [0.0, T['king'], T['to'], T['flagship'], T['vessel'], T['she'], T['in'], T['oak'], T['it'], T['two'], T['she2'], END]
lp_ = lone_root.location; f0 = fleet[0].location; f4 = fleet[4].location
CAMS = [
 ((lp_.x-8, lp_.y-44, 5), (lp_.x+4, lp_.y-38, 4), (lp_.x, lp_.y, 5), (lp_.x, lp_.y, 6)),                 # 1 one small boat on a black sea
 ((-125, -50, 5), (-40, -48, 4), (-60, -26, 1), (10, -24, 1)),                                              # 2 the red route sweeps across the Baltic
 ((f0.x-8, f0.y-30, 4), (f4.x-10, f4.y-28, 3.5), (f0.x+6, f0.y, 5), (f4.x-8, f4.y, 5)),                    # 3 a row of small boats: a navy
 ((42, -30, 2), (36, -28, 3), (4, 0, 9), (6, 0, 11)),                                               # 4 low, looking up at the flagship
 ((-6, -42, 10), (8, -40, 12), (3, 0, 10), (3, 0, 11)),                                                     # 5 the whole hull, wide
 ((-42, -24, 8), (-36, -28, 9), (-4, 0, 11), (0, 0, 12)),                                                     # 6 "Vasa" title beat
 ((-5.5, -14, PIER_TOP+1.8), (-1.5, -13, PIER_TOP+1.4), (-4, -9, PIER_TOP+1.0), (0, -9, PIER_TOP+0.8)),     # 7 shipyard pier, keel laid
 ((28, -8, 5.5), (26, -7, 6), (21, 0, 6), (20.5, 0, 6.5)),                                                        # 8 close on the stem, carvers
 ((-1, -15.5, PIER_TOP+2.6), (-1.5, -14.5, PIER_TOP+2.4), (-5, -9, PIER_TOP+0.8), (-4.5, -9, PIER_TOP+0.9)), # 9 a fortune: barrels and crates
 ((-60, -45, 12), (-26, -40, 11), (0, 0, 9), (4, 0, 10)),                                                   # 10 ship ready, route ahead
 ((-30, -40, 11), (-24, -37, 10), (3, 0, 12), (3, 0, 14)),                                                  # 11 built to be remembered
]
SHOTS = [(cuts[i], cuts[i+1] - 1.0/FPS, *CAMS[i]) for i in range(len(CAMS))]
json.dump({'shots': [(round(a,3), round(b,3)) for a, b, *_ in SHOTS], 'end': END}, open(os.path.join(OUT, 'shots.json'), 'w'))

bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam; cam.data.lens = 38
bpy.ops.object.empty_add(location=(0, 0, 0)); tgt = bpy.context.object; tgt.name = 'cam_target'
tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
f = lambda t: int(round(t*FPS)) + 1
def fcs(a):
    return a.fcurves if hasattr(a, 'fcurves') else a.layers[0].strips[0].channelbags[0].fcurves
for t0, t1, c0, c1, g0, g1 in SHOTS:
    for fr, c, g in ((f(t0), c0, g0), (f(t1), c1, g1)):
        cam.location = c; cam.keyframe_insert('location', frame=fr)
        tgt.location = g; tgt.keyframe_insert('location', frame=fr)
for ob in (cam, tgt):
    for fc in fcs(ob.animation_data.action):
        for i, k in enumerate(fc.keyframe_points):
            k.interpolation = 'SINE' if i % 2 == 0 else 'CONSTANT'   # eased move inside a shot, clean hold into the cut
            k.easing = 'EASE_IN_OUT'
sc.frame_start, sc.frame_end = 1, f(END)

if MODE == 'stills':
    for i, (t0, t1, *_) in enumerate(SHOTS):
        t = (t0 + t1) / 2
        sc.frame_set(f(t)); sc.render.filepath = os.path.join(OUT, f'still_{i+1:02d}.png'); bpy.ops.render.render(write_still=True)
else:
    if os.environ.get('FRAMES'): sc.frame_start, sc.frame_end = map(int, os.environ['FRAMES'].split('-'))
    sc.render.filepath = os.path.join(OUT, 'f_'); bpy.ops.render.render(animation=True)
