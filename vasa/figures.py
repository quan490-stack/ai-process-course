"""Procedural stick figures (shared by every chapter). A person is a head, a torso and four straight limbs on
pivots, so they can walk, run, stand, fall. Parts are named fig_* (allowed by the asset audit as procedural)."""
import bpy, math

def _mat(color=(0.62, 0.62, 0.64, 1), rough=0.6, emit=0.0):
    m = bpy.data.materials.new('fig'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = color; b.inputs['Roughness'].default_value = rough
    if emit: b.inputs['Emission Color'].default_value = color; b.inputs['Emission Strength'].default_value = emit
    return m

def _bar(sc, name, length, radius, mat, parent, loc):
    """Cylinder hanging DOWN from its pivot (origin at the top end)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=radius, depth=length)
    o = bpy.context.object; o.name = name; o.data.materials.append(mat)
    for v in o.data.vertices: v.co.z -= length/2        # origin at the top
    o.parent = parent; o.location = loc
    return o

class Figure:
    def __init__(self, sc, name, loc=(0, 0, 0), h=1.8, rot_z=0.0, mat=None):
        self.h = h; mat = mat or _mat()
        self.root = bpy.data.objects.new(f'fig_{name}_root', None); sc.collection.objects.link(self.root)
        self.root.location = loc; self.root.rotation_euler = (0, 0, rot_z)
        r = 0.045*h/1.8*1.0
        def pivot(n, p):
            e = bpy.data.objects.new(f'fig_{name}_{n}', None); sc.collection.objects.link(e); e.parent = self.root; e.location = p; return e
        hip, sh = 0.52*h, 0.80*h
        self.hip_l, self.hip_r = pivot('hipL', (-0.09*h/1.8, 0, hip)), pivot('hipR', (0.09*h/1.8, 0, hip))
        self.sh_l, self.sh_r = pivot('shL', (-0.2*h/1.8, 0, sh)), pivot('shR', (0.2*h/1.8, 0, sh))
        self.spine = pivot('spine', (0, 0, hip))
        for p, n in ((self.hip_l, 'legL'), (self.hip_r, 'legR')): _bar(sc, f'fig_{name}_{n}', 0.52*h, r, mat, p, (0, 0, 0))
        for p, n in ((self.sh_l, 'armL'), (self.sh_r, 'armR')): _bar(sc, f'fig_{name}_{n}', 0.38*h, r*0.85, mat, p, (0, 0, 0))
        # torso rides on the spine pivot (so the whole upper body can lean)
        self.sh_l.parent = self.spine; self.sh_r.parent = self.spine
        self.sh_l.location = (-0.2*h/1.8, 0, sh-hip); self.sh_r.location = (0.2*h/1.8, 0, sh-hip)
        t = _bar(sc, f'fig_{name}_torso', 0.28*h, r*1.5, mat, self.spine, (0, 0, sh-hip))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.085*h, segments=14, ring_count=9)
        hd = bpy.context.object; hd.name = f'fig_{name}_head'; hd.data.materials.append(mat); hd.parent = self.spine; hd.location = (0, 0, sh-hip+0.11*h)
        self.parts = [self.root]
        self.pivots = [self.hip_l, self.hip_r, self.sh_l, self.sh_r, self.spine]

    def key(self, ob, frame, rot=None, loc=None, scale=None):
        if rot is not None: ob.rotation_euler = rot; ob.keyframe_insert('rotation_euler', frame=frame)
        if loc is not None: ob.location = loc; ob.keyframe_insert('location', frame=frame)
        if scale is not None: ob.scale = scale; ob.keyframe_insert('scale', frame=frame)

    def gait(self, f0, f1, cycle=14, swing=0.55, arm=0.45):
        """Walk (cycle ~16 frames, swing 0.5) or run (cycle ~10, swing 0.9) between two frames; limbs swing about X."""
        for fr in range(f0, f1+1, max(1, cycle//2)):
            ph = (fr-f0)/(cycle/2); s = 1 if int(round(ph)) % 2 == 0 else -1
            self.key(self.hip_l, fr, rot=(s*swing, 0, 0)); self.key(self.hip_r, fr, rot=(-s*swing, 0, 0))
            self.key(self.sh_l, fr, rot=(-s*arm, 0, 0)); self.key(self.sh_r, fr, rot=(s*arm, 0, 0))

    def stand(self, frame):
        for p in (self.hip_l, self.hip_r, self.sh_l, self.sh_r, self.spine): self.key(p, frame, rot=(0, 0, 0))

    def fall_back(self, f0, f1):
        """Topple backwards, arms flung up."""
        self.key(self.root, f0, rot=(0, 0, self.root.rotation_euler.z)); self.key(self.root, f1, rot=(math.radians(-85), 0, self.root.rotation_euler.z))
        self.key(self.sh_l, f1, rot=(math.radians(-150), 0, math.radians(-20))); self.key(self.sh_r, f1, rot=(math.radians(-150), 0, math.radians(20)))
