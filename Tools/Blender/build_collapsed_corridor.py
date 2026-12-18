# Builds a collapsed corridor dead end for unused doorways: one 3x3 m corridor cell open towards +z
# (the room), with the corridor's end arch, a broken vault and a rubble heap up to the ceiling.
# Run: blender -b --factory-startup -P build_collapsed_corridor.py -- <out.blend>
# Coordinates are Unity space of the cell (centre = origin, floor at -1.2) converted to the Blender
# frame of fort_corridors.fbx: (bx, by, bz) = (-ux, -uz, uy).
import bpy, bmesh, math, sys, random
from mathutils import Vector, Matrix, noise

OUT = sys.argv[sys.argv.index('--') + 1]
random.seed(11)

FLOOR = -1.2
HALF = 1.25                     # inner wall
SHELL = 1.3                     # outer skin
TOP = 2.45                      # roof of the cell (next floor's floor is at 2.8)
CAVE = 2.2                      # mean height of the cavity left by the fallen vault
Z_OPEN, Z_BACK = 1.5, -1.5
FRAME_Z = 1.33                  # depth of the end arch, like the corridor tiles
# corridor section, measured on fort_corridors.fbx
VAULT = [(1.25, 0.855), (0.994, 1.36), (0.485, 1.709), (0.0, 1.797)]
FRAME_IN = [(1.085, 0.826), (0.862, 1.264), (0.421, 1.567), (0.0, 1.643)]
SKIRT_X, SKIRT_Y = 1.129, -0.37

bm = bmesh.new()
MATS = {'main': 0, 'flagstone': 1, 'arch': 2, 'floor': 3}
UP, DOWN = (0, 1, 0), (0, -1, 0)
vcache = {}

def V(x, y, z):
    k = (round(x, 4), round(y, 4), round(z, 4))
    if k not in vcache:
        vcache[k] = bm.verts.new((-x, -z, y))
    return vcache[k]

def U2B(n):
    return Vector((-n[0], -n[2], n[1]))

def face(pts, mat, normal):
    vs = []
    for p in pts:
        v = V(*p)
        if not vs or vs[-1] is not v:
            vs.append(v)
    if len(vs) > 2 and vs[0] is vs[-1]:
        vs.pop()
    if len(set(vs)) < 3:
        return
    n = Vector((0, 0, 0))
    for i, a in enumerate(vs):
        b = vs[(i + 1) % len(vs)]
        n.x += (a.co.y - b.co.y) * (a.co.z + b.co.z)
        n.y += (a.co.z - b.co.z) * (a.co.x + b.co.x)
        n.z += (a.co.x - b.co.x) * (a.co.y + b.co.y)
    if n.dot(U2B(normal)) < 0:
        vs.reverse()
    try:
        bm.faces.new(vs).material_index = MATS[mat]
    except ValueError:
        pass

def mirror(profile):
    """Full arch from the left springing over the crown to the right springing."""
    return [(-u, h) for u, h in profile] + [(u, h) for u, h in reversed(profile[:-1])]

ARCH = mirror(VAULT)            # 7 points, x from -1.25 to 1.25
ARCH_IN = mirror(FRAME_IN)

def vault_h(x):
    for (xa, ha), (xb, hb) in zip(ARCH, ARCH[1:]):
        if xa <= x <= xb:
            return ha + (hb - ha) * (x - xa) / (xb - xa)
    return VAULT[0][1]

# where the vault broke off: jagged line, deeper at the sides
def break_z(x):
    return 0.15 + 0.35 * (abs(x) / HALF) ** 1.5 + 0.18 * noise.noise(Vector((x * 2.1, 0.3, 0.7)))

def cave_h(x, z):
    return CAVE + 0.18 * noise.noise(Vector((x * 1.3, z * 1.3, 2.0)))

def rubble_h(x, z):
    """Heap of fallen stone: toe near the doorway, reaching the cavity roof at the back."""
    t = min(1.0, max(0.0, (0.95 - z) / 2.1))
    s = t * t * (3 - 2 * t)
    h = FLOOR + (CAVE + 0.4 - FLOOR) * s
    h += 0.25 * s * (abs(x) / HALF) ** 2                       # stones pile up against the walls
    lump = 0.3 * noise.noise(Vector((x * 2.2, z * 2.2, 5.0))) + 0.15 * noise.noise(Vector((x * 5.5, z * 5.5, 9.0)))
    h += lump * min(1.0, 4 * t)
    return min(h, cave_h(x, z) - 0.02) if z < break_z(x) else min(h, vault_h(x) - 0.05)

XS = [-HALF + 2 * HALF * i / 12 for i in range(13)]
ZS = [Z_BACK + (FRAME_Z - Z_BACK) * j / 18 for j in range(19)]

# ---------------------------------------------------------------- floor and walls
face([(-SKIRT_X, FLOOR, Z_BACK), (SKIRT_X, FLOOR, Z_BACK), (SKIRT_X, FLOOR, Z_OPEN), (-SKIRT_X, FLOOR, Z_OPEN)], 'floor', UP)
for sx in (-1, 1):
    inward = (-sx, 0, 0)
    face([(sx * SKIRT_X, FLOOR, Z_BACK), (sx * SKIRT_X, FLOOR, FRAME_Z), (sx * SKIRT_X, SKIRT_Y, FRAME_Z), (sx * SKIRT_X, SKIRT_Y, Z_BACK)], 'main', inward)
    face([(sx * SKIRT_X, SKIRT_Y, Z_BACK), (sx * SKIRT_X, SKIRT_Y, FRAME_Z), (sx * HALF, SKIRT_Y + 0.05, FRAME_Z), (sx * HALF, SKIRT_Y + 0.05, Z_BACK)], 'main', UP)
    face([(sx * HALF, SKIRT_Y + 0.05, Z_BACK), (sx * HALF, SKIRT_Y + 0.05, FRAME_Z), (sx * HALF, VAULT[0][1], FRAME_Z), (sx * HALF, VAULT[0][1], Z_BACK)], 'main', inward)
    # cavity side walls above the springing (hidden behind the intact vault further forward)
    zc = break_z(sx * HALF) + 0.45
    face([(sx * HALF, VAULT[0][1], Z_BACK), (sx * HALF, VAULT[0][1], zc), (sx * HALF, cave_h(sx * HALF, zc), zc), (sx * HALF, cave_h(sx * HALF, Z_BACK), Z_BACK)], 'main', inward)
    # outer skin
    face([(sx * SHELL, FLOOR, Z_BACK), (sx * SHELL, FLOOR, Z_OPEN), (sx * SHELL, TOP, Z_OPEN), (sx * SHELL, TOP, Z_BACK)], 'main', (sx, 0, 0))
face([(-SHELL, TOP, Z_BACK), (SHELL, TOP, Z_BACK), (SHELL, TOP, Z_OPEN), (-SHELL, TOP, Z_OPEN)], 'main', UP)
face([(-SHELL, FLOOR, Z_BACK), (SHELL, FLOOR, Z_BACK), (SHELL, TOP, Z_BACK), (-SHELL, TOP, Z_BACK)], 'main', (0, 0, -1))
face([(-HALF, FLOOR, Z_BACK), (HALF, FLOOR, Z_BACK), (HALF, TOP, Z_BACK), (-HALF, TOP, Z_BACK)], 'main', (0, 0, 1))

# ---------------------------------------------------------------- intact vault and its broken edge
for (xa, ha), (xb, hb) in zip(ARCH, ARCH[1:]):
    subs = [xa + (xb - xa) * k / 3 for k in range(4)]
    for x0, x1 in zip(subs, subs[1:]):
        y0, y1 = vault_h(x0), vault_h(x1)
        z0, z1 = break_z(x0), break_z(x1)
        face([(x0, y0, z0), (x1, y1, z1), (x1, y1, FRAME_Z), (x0, y0, FRAME_Z)], 'main', DOWN)
        # broken edge: a jagged bevel showing the thickness of the vault from below
        face([(x0, y0, z0), (x1, y1, z1), (x1 * 1.06, y1 + 0.28, z1 - 0.12), (x0 * 1.06, y0 + 0.28, z0 - 0.12)], 'arch', (0, -0.5, -1))
# cavity roof and the face closing it above the intact vault
for i in range(len(XS) - 1):
    for j in range(len(ZS) - 1):
        x0, x1, z0, z1 = XS[i], XS[i + 1], ZS[j], ZS[j + 1]
        zc = break_z((x0 + x1) / 2) + 0.45
        if z0 >= zc:
            continue
        z1 = min(z1, zc)
        face([(x0, cave_h(x0, z0), z0), (x1, cave_h(x1, z0), z0), (x1, cave_h(x1, z1), z1), (x0, cave_h(x0, z1), z1)], 'main', DOWN)
for x0, x1 in zip(XS, XS[1:]):
    z0, z1 = break_z(x0) + 0.45, break_z(x1) + 0.45
    face([(x0, vault_h(x0), z0), (x1, vault_h(x1), z1), (x1, cave_h(x1, z1), z1), (x0, cave_h(x0, z0), z0)], 'main', (0, 0, -1))

# ---------------------------------------------------------------- rubble heap
for i in range(len(XS) - 1):
    for j in range(len(ZS) - 1):
        x0, x1, z0, z1 = XS[i], XS[i + 1], ZS[j], ZS[j + 1]
        q = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        hs = [rubble_h(x, z) for x, z in q]
        if max(hs) <= FLOOR + 0.01:
            continue
        pts = [(x, max(h, FLOOR + 0.005), z) for (x, z), h in zip(q, hs)]
        face(pts[:3], 'main', UP)
        face([pts[0], pts[2], pts[3]], 'main', UP)

# ---------------------------------------------------------------- loose stones and vault blocks
def rock(center, radius, mat, squash=0.7, yaw=0.0):
    ico = bmesh.new()
    bmesh.ops.create_icosphere(ico, subdivisions=1, radius=1.0)
    m = Matrix.Rotation(math.radians(yaw), 3, 'Y')
    pts = {}
    for v in ico.verts:
        d = v.co.copy()
        d *= radius * random.uniform(0.75, 1.2)
        d.y *= squash
        pts[v.index] = Vector(center) + m @ d
    for f in ico.faces:
        ps = [tuple(pts[v.index]) for v in f.verts]
        c = sum((pts[v.index] for v in f.verts), Vector()) / 3 - Vector(center)
        face(ps, mat, tuple(c))
    ico.free()

def block(center, size, yaw, tilt, mat='arch'):
    hx, hy, hz = (s / 2 for s in size)
    m = Matrix.Rotation(math.radians(yaw), 3, 'Y') @ Matrix.Rotation(math.radians(tilt), 3, 'X')
    cs = [Vector(center) + m @ Vector((sx * hx, sy * hy, sz * hz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    for q in [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]:
        c = sum((cs[i] for i in q), Vector()) / 4 - Vector(center)
        face([tuple(cs[i]) for i in q], mat, tuple(c))

for _ in range(42):
    x = random.uniform(-1.1, 1.1)
    z = random.uniform(-0.9, 1.15)
    r = random.uniform(0.1, 0.28) if z > 0.5 else random.uniform(0.18, 0.45)
    y = max(FLOOR, rubble_h(x, z)) + r * 0.05
    ceiling = cave_h(x, z) if z < break_z(x) else vault_h(x)
    if y + r * 1.2 > ceiling - 0.05:     # keep stones inside the cell (the next floor is 4 m up)
        continue
    rock((x, y, z), r, random.choice(['main', 'main', 'floor', 'arch']), yaw=random.uniform(0, 360))
# voussoirs of the fallen vault
for x, z, yaw, tilt in [(-0.55, 0.95, 20, 12), (0.6, 0.65, -35, -18), (0.1, 0.25, 70, 35), (-0.7, -0.1, 110, -40), (0.75, -0.35, 15, 50)]:
    y = max(FLOOR, rubble_h(x, z)) + 0.12
    block((x, y, z), (0.55, 0.22, 0.32), yaw, tilt)

# ---------------------------------------------------------------- end arch towards the room
for (a, b), (c, d) in zip(zip(ARCH_IN, ARCH_IN[1:]), zip(ARCH, ARCH[1:])):
    (xa, ha), (xb, hb), (xc, hc), (xd, hd) = a, b, c, d
    face([(xa, ha, Z_OPEN), (xb, hb, Z_OPEN), (xd, hd, Z_OPEN), (xc, hc, Z_OPEN)], 'arch', (0, 0, 1))
    face([(xa, ha, FRAME_Z), (xb, hb, FRAME_Z), (xd, hd, FRAME_Z), (xc, hc, FRAME_Z)], 'arch', (0, 0, -1))
    mx, my = (xa + xb) / 2, (ha + hb) / 2
    face([(xa, ha, FRAME_Z), (xb, hb, FRAME_Z), (xb, hb, Z_OPEN), (xa, ha, Z_OPEN)], 'arch', (-mx, -(my - 0.5), 0))
for sx in (-1, 1):
    xi, xo = sx * FRAME_IN[0][0], sx * VAULT[0][0]
    face([(xi, FLOOR, Z_OPEN), (xo, FLOOR, Z_OPEN), (xo, VAULT[0][1], Z_OPEN), (xi, FRAME_IN[0][1], Z_OPEN)], 'arch', (0, 0, 1))
    face([(xi, FLOOR, FRAME_Z), (xo, FLOOR, FRAME_Z), (xo, VAULT[0][1], FRAME_Z), (xi, FRAME_IN[0][1], FRAME_Z)], 'arch', (0, 0, -1))
    face([(xi, FLOOR, FRAME_Z), (xi, FLOOR, Z_OPEN), (xi, FRAME_IN[0][1], Z_OPEN), (xi, FRAME_IN[0][1], FRAME_Z)], 'arch', (-sx, 0, 0))
    # front cap between the corridor section and the outer skin
    face([(sx * HALF, FLOOR, Z_OPEN), (sx * SHELL, FLOOR, Z_OPEN), (sx * SHELL, TOP, Z_OPEN), (sx * HALF, TOP, Z_OPEN)], 'main', (0, 0, 1))
for (xa, ha), (xb, hb) in zip(ARCH, ARCH[1:]):
    face([(xa, ha, Z_OPEN), (xb, hb, Z_OPEN), (xb, TOP, Z_OPEN), (xa, TOP, Z_OPEN)], 'main', (0, 0, 1))

# ---------------------------------------------------------------- finish
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('corridor_collapsed')
bm.to_mesh(me)
bm.free()
for name in ['main', 'flagstone', 'arch', 'floor']:
    me.materials.append(bpy.data.materials.new(name))
ob = bpy.data.objects.new('corridor_collapsed', me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=3.0)
bpy.ops.object.mode_set(mode='OBJECT')
print('verts', len(me.vertices), 'faces', len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
