# Builds a fire pit: a ring of stones, an ash bed and a teepee of logs. Origin = centre on the floor.
# Run: blender -b --factory-startup -P build_campfire.py -- <out.blend>
# Coordinates are Unity space (y up) converted to the Blender frame of fort_corridors.fbx: (-ux, -uz, uy).
import bpy, bmesh, math, sys, random
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index('--') + 1]
random.seed(3)
bm = bmesh.new()
MATS = {'main': 0, 'arch': 1, 'ash': 2, 'wood': 3}
vcache = {}

def V(p):
    k = tuple(round(c, 4) for c in p)
    if k not in vcache:
        vcache[k] = bm.verts.new((-p[0], -p[2], p[1]))
    return vcache[k]

def face(pts, mat, normal):
    vs = [V(p) for p in pts]
    if len(set(vs)) < 3:
        return
    n = (vs[1].co - vs[0].co).cross(vs[2].co - vs[0].co)
    if n.dot(Vector((-normal[0], -normal[2], normal[1]))) < 0:
        vs.reverse()
    try:
        bm.faces.new(vs).material_index = MATS[mat]
    except ValueError:
        pass

# ash bed: a low mound
RINGS = [(0.0, 0.07), (0.2, 0.06), (0.38, 0.035), (0.55, 0.0)]
N = 16
for (r0, h0), (r1, h1) in zip(RINGS, RINGS[1:]):
    for i in range(N):
        a0, a1 = 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
        j0 = 1 + 0.08 * math.sin(3 * a0)
        j1 = 1 + 0.08 * math.sin(3 * a1)
        p = lambda r, a, h, j: (r * j * math.cos(a), h, r * j * math.sin(a))
        face([p(r0, a0, h0, j0), p(r1, a0, h1, j0), p(r1, a1, h1, j1), p(r0, a1, h0, j1)], 'ash', (0, 1, 0))

def rock(center, radius, squash, yaw, mat):
    ico = bmesh.new()
    bmesh.ops.create_icosphere(ico, subdivisions=1, radius=1.0)
    m = Matrix.Rotation(math.radians(yaw), 3, 'Y')
    pts = {}
    for v in ico.verts:
        d = v.co * radius * random.uniform(0.8, 1.15)
        d.y *= squash
        pts[v.index] = Vector(center) + m @ d
    for f in ico.faces:
        c = sum((pts[v.index] for v in f.verts), Vector()) / 3 - Vector(center)
        face([tuple(pts[v.index]) for v in f.verts], mat, tuple(c))
    ico.free()

# stone ring
STONES = 12
for i in range(STONES):
    a = 2 * math.pi * (i + random.uniform(-0.15, 0.15)) / STONES
    r = 0.62 + random.uniform(-0.03, 0.04)
    size = random.uniform(0.13, 0.19)
    rock((r * math.cos(a), size * 0.45, r * math.sin(a)), size, 0.7, random.uniform(0, 360), random.choice(['main', 'arch']))

def log(p0, p1, radius, sides=7):
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0).normalized()
    side = axis.cross(Vector((0, 1, 0)))
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(axis).normalized()
    rings = []
    for p in (p0, p1):
        rings.append([p + (side * math.cos(2 * math.pi * k / sides) + up * math.sin(2 * math.pi * k / sides)) * radius
                      * random.uniform(0.9, 1.08) for k in range(sides)])
    for k in range(sides):
        a, b = rings[0][k], rings[0][(k + 1) % sides]
        c, d = rings[1][(k + 1) % sides], rings[1][k]
        mid = (a + b + c + d) / 4 - (p0 + p1) / 2
        face([tuple(a), tuple(b), tuple(c), tuple(d)], 'wood', tuple(mid))
    face([tuple(v) for v in rings[0]], 'ash', tuple(-axis))     # charred ends
    face([tuple(v) for v in rings[1]], 'ash', tuple(axis))

# teepee of logs leaning together over the centre
LOGS = 6
for i in range(LOGS):
    a = 2 * math.pi * (i + 0.3) / LOGS + random.uniform(-0.15, 0.15)
    base = (0.42 * math.cos(a), 0.05, 0.42 * math.sin(a))
    tip = (0.06 * math.cos(a + 0.6), 0.62 + random.uniform(-0.05, 0.05), 0.06 * math.sin(a + 0.6))
    log(base, tip, random.uniform(0.045, 0.06))
# two logs lying in the embers and one spare by the ring
log((-0.38, 0.07, -0.12), (0.34, 0.09, 0.18), 0.065)
log((-0.1, 0.06, 0.36), (0.15, 0.1, -0.34), 0.055)
log((0.78, 0.06, -0.45), (1.25, 0.07, 0.05), 0.07)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('campfire')
bm.to_mesh(me)
bm.free()
for name in ['main', 'arch', 'ash', 'wood']:
    me.materials.append(bpy.data.materials.new(name))
ob = bpy.data.objects.new('campfire', me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=1.0)
bpy.ops.object.mode_set(mode='OBJECT')
print('verts', len(me.vertices), 'faces', len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
