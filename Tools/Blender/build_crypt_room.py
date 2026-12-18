# Builds the "Crypt" room: 3x3 cells, groin-vaulted hall with 4 columns.
# Coordinates are written in Unity room space (x right, z forward, y up; cell (0,0) centre = origin)
# and converted to the Blender frame of fort_corridors.fbx at the end: (bx, by, bz) = (-ux, -uz, uy).
import bpy, bmesh, math, sys
from mathutils import Vector

OUT = sys.argv[sys.argv.index('--')+1]
CELL = 3.0
W, D = 3, 3
FLOOR = -1.2                    # corridor floor height
T = 0.25                        # wall thickness
X0, X1 = -1.5, W*CELL-1.5       # outer boundary
Z0, Z1 = -1.5, D*CELL-1.5
IX0, IX1, IZ0, IZ1 = X0+T, X1-T, Z0+T, Z1-T
SPRING, CROWN = 0.855, 2.35     # vault springing (= corridor springing) and crown
ROOF = 2.55
# corridor opening profile (half width 1.25, springing 0.855, crown 1.797), from the 2ex_straight section
PROFILE = [(1.25, SPRING), (0.994, 1.36), (0.485, 1.709), (0.0, 1.797)]
HALF = 1.25
# doors: (side, cell index along the side)
DOORS = [('S', 1), ('E', 1), ('N', 0)]
COLUMNS = [(1.5, 1.5), (4.5, 1.5), (1.5, 4.5), (4.5, 4.5)]

def arch_h(u):
    """Height of the corridor opening at lateral offset u (|u| <= 1.25)."""
    u = abs(u)
    pts = PROFILE
    for (a, ha), (b, hb) in zip(pts, pts[1:]):
        if b <= u <= a:
            t = (a-u)/(a-b) if a != b else 0
            return ha + (hb-ha)*t
    return pts[-1][1]

def f(d):
    d = min(abs(d), 1.5)
    return SPRING + (CROWN-SPRING)*math.sqrt(max(0.0, 1-(d/1.5)**2))

def bay_d(v):
    return v - CELL*round(v/CELL)

def H(x, z):
    return max(f(bay_d(x)), f(bay_d(z)))

bm = bmesh.new()
UP, DOWN = (0, 1, 0), (0, -1, 0)
mats = {'main': 0, 'flagstone': 1, 'arch': 2, 'floor': 3}
vcache = {}
def V(x, y, z):
    k = (round(x, 4), round(y, 4), round(z, 4))
    if k not in vcache:
        vcache[k] = bm.verts.new((-x, -z, y))
    return vcache[k]
def U2B(n):
    return Vector((-n[0], -n[2], n[1]))
def face(pts, mat, normal):
    """normal: wanted facing direction in Unity room space."""
    vs = [V(*p) for p in pts]
    a, b, c = (v.co for v in vs[:3])
    g = (b-a).cross(c-a)
    if g.length < 1e-9 and len(vs) > 3:
        g = (c-a).cross(vs[3].co-a)
    if g.dot(U2B(normal)) < 0: vs.reverse()
    # drop consecutive duplicates (degenerate edges)
    out = []
    for v in vs:
        if not out or out[-1] is not v: out.append(v)
    if len(out) > 2 and out[0] is out[-1]: out.pop()
    if len(set(out)) < 3: return
    try:
        fc = bm.faces.new(out)
        fc.material_index = mats[mat]
    except ValueError:
        pass

def frange(a, b, step, extra=()):
    n = max(1, int(math.ceil((b-a)/step - 1e-9)))
    s = {round(a + (b-a)*i/n, 5) for i in range(n+1)}
    s |= {round(e, 5) for e in extra if a-1e-9 <= e <= b+1e-9}
    return sorted(s)

def door_spans(side):
    spans = []
    for s, i in DOORS:
        if s == side:
            c = i*CELL
            spans.append((c-HALF, c+HALF))
    return spans

# Side description: wall runs along parameter u, interior plane coordinate, outward normal
SIDES = {
    'S': dict(axis='x', inner=IZ0, outer=Z0, umin=IX0, umax=IX1, out=(0, -1)),
    'N': dict(axis='x', inner=IZ1, outer=Z1, umin=IX0, umax=IX1, out=(0, 1)),
    'W': dict(axis='z', inner=IX0, outer=X0, umin=IZ0, umax=IZ1, out=(-1, 0)),
    'E': dict(axis='z', inner=IX1, outer=X1, umin=IZ0, umax=IZ1, out=(1, 0)),
}
def P(side, u, n, y):
    """Point on a wall: u along the wall, n = plane coordinate (z for S/N, x for W/E)."""
    return (u, y, n) if SIDES[side]['axis'] == 'x' else (n, y, u)

def wall_face(side, pts, mat, facing_out):
    o = SIDES[side]['out']
    k = 1 if facing_out else -1
    face(pts, mat, (o[0]*k, 0, o[1]*k))

# ---------- floor ----------
xs = frange(IX0, IX1, 1.5, [1.5, 4.5])
zs = frange(IZ0, IZ1, 1.5, [1.5, 4.5])
for i in range(len(xs)-1):
    for j in range(len(zs)-1):
        x0, x1, z0, z1 = xs[i], xs[i+1], zs[j], zs[j+1]
        cx, cz = (x0+x1)/2, (z0+z1)/2
        mat = 'flagstone' if (1.5 < cx < 4.5 and 1.5 < cz < 4.5) else 'floor'
        face([(x0, FLOOR, z0), (x0, FLOOR, z1), (x1, FLOOR, z1), (x1, FLOOR, z0)], mat, UP)
# ---------- vault ----------
STEP = 0.1875
vx = frange(IX0, IX1, STEP, [1.5, 4.5, 0, 3, 6])
vz = frange(IZ0, IZ1, STEP, [1.5, 4.5, 0, 3, 6])
for i in range(len(vx)-1):
    for j in range(len(vz)-1):
        q = [(vx[i], vz[j]), (vx[i+1], vz[j]), (vx[i+1], vz[j+1]), (vx[i], vz[j+1])]
        # split along the diagonal that follows the groin (keeps creases sharp)
        dxc, dzc = bay_d((vx[i]+vx[i+1])/2), bay_d((vz[j]+vz[j+1])/2)
        tris = [[q[0], q[1], q[2]], [q[0], q[2], q[3]]] if dxc*dzc > 0 else [[q[0], q[1], q[3]], [q[1], q[2], q[3]]]
        for t in tris:
            face([(x, H(x, z), z) for x, z in t], 'main', DOWN)
# ---------- walls ----------
for side, s in SIDES.items():
    spans = door_spans(side)
    edges = [e for sp in spans for e in sp]
    us = frange(s['umin'], s['umax'], STEP, edges + [1.5, 4.5, 0, 3, 6])
    def in_door(u):
        return any(a-1e-6 <= u <= b+1e-6 for a, b in spans)
    def bottom(u, mid):
        for a, b in spans:
            if a-1e-6 <= mid <= b+1e-6:
                return arch_h(u - (a+b)/2)
        return FLOOR
    for k in range(len(us)-1):
        u0, u1 = us[k], us[k+1]
        mid = (u0+u1)/2
        b0, b1 = bottom(u0, mid), bottom(u1, mid)
        def top(u):
            return H(*((u, s['inner']) if s['axis'] == 'x' else (s['inner'], u)))
        n = s['inner']
        wall_face(side, [P(side, u0, n, b0), P(side, u1, n, b1), P(side, u1, n, top(u1)), P(side, u0, n, top(u0))], 'main', facing_out=False)
        # outer skin
        n2 = s['outer']
        wall_face(side, [P(side, u0, n2, b0), P(side, u1, n2, b1), P(side, u1, n2, ROOF), P(side, u0, n2, ROOF)], 'main', facing_out=True)
        # skirting ledge like the corridors (except under doors)
        if not in_door(mid):
            o = s['out']
            n3 = n - 0.12*(o[0] + o[1])
            wall_face(side, [P(side, u0, n3, FLOOR), P(side, u1, n3, FLOOR), P(side, u1, n3, -0.9), P(side, u0, n3, -0.9)], 'main', facing_out=False)
            # ledge top
            face([P(side, u0, n, -0.9), P(side, u1, n, -0.9), P(side, u1, n3, -0.9), P(side, u0, n3, -0.9)], 'main', UP)
    # ledge end caps next to doors and room corners are hidden by the neighbour wall / pilaster
    # ---------- door passages ----------
    for a, b in spans:
        c = (a+b)/2
        us2 = sorted({a, b} | {round(c + sgn*p[0], 5) for p in PROFILE for sgn in (1, -1)})
        n_in, n_out = s['inner'], s['outer']
        # passage floor
        face([P(side, a, n_in, FLOOR), P(side, b, n_in, FLOOR), P(side, b, n_out, FLOOR), P(side, a, n_out, FLOOR)], 'floor', UP)
        # jambs
        for u in (a, b):
            sg = 1 if u < c else -1
            face([P(side, u, n_in, FLOOR), P(side, u, n_out, FLOOR), P(side, u, n_out, SPRING), P(side, u, n_in, SPRING)], 'main', P(side, sg, 0, 0))
        # soffit
        for k in range(len(us2)-1):
            u0, u1 = us2[k], us2[k+1]
            h0, h1 = arch_h(u0-c), arch_h(u1-c)
            face([P(side, u0, n_in, h0), P(side, u1, n_in, h1), P(side, u1, n_out, h1), P(side, u0, n_out, h0)], 'main', DOWN)
        # arch frame on the room side: ring 0.2 wide, sticking out 0.08
        o = s['out']
        n_f = n_in - 0.08*(o[0]+o[1])
        ring_in = [(u, arch_h(u-c)) for u in us2]
        ring_in = [(a, FLOOR)] + ring_in + [(b, FLOOR)]
        def offset(u, h):
            du = u - c
            if h <= SPRING + 1e-6:
                return (c + math.copysign(HALF+0.2, du), h)
            # radial offset from the arch centre at springing height
            vec = Vector((du, h - SPRING*0.6)).normalized()
            return (u + vec.x*0.2, h + vec.y*0.2)
        ring_out = [offset(u, h) for u, h in ring_in]
        for k in range(len(ring_in)-1):
            (ua, ha), (ub, hb) = ring_in[k], ring_in[k+1]
            (oa, ga), (ob, gb) = ring_out[k], ring_out[k+1]
            face([P(side, ua, n_f, ha), P(side, ub, n_f, hb), P(side, ob, n_f, gb), P(side, oa, n_f, ga)], 'arch', (-o[0], 0, -o[1]))
            # inner and outer reveal of the frame
            mu, mh = (ua+ub)/2 - c, (ha+hb)/2 - SPRING*0.6
            face([P(side, ua, n_in, ha), P(side, ub, n_in, hb), P(side, ub, n_f, hb), P(side, ua, n_f, ha)], 'arch', P(side, -mu, 0, -mh))
            face([P(side, oa, n_in, ga), P(side, ob, n_in, gb), P(side, ob, n_f, gb), P(side, oa, n_f, ga)], 'arch', P(side, mu, 0, mh))
# ---------- roof ----------
face([(X0, ROOF, Z0), (X1, ROOF, Z0), (X1, ROOF, Z1), (X0, ROOF, Z1)], 'main', UP)

# ---------- columns & pilasters ----------
def box(x0, x1, y0, y1, z0, z1, mat, top=True, bottom=False):
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]
    fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if top: fs.append((4, 5, 6, 7))
    if bottom: fs.append((3, 2, 1, 0))
    ctr = ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)
    for fi in fs:
        pts = [c[i] for i in fi]
        m = [sum(p[k] for p in pts)/4 - ctr[k] for k in range(3)]
        face(pts, mat, m)
def prism(cx, cz, r, y0, y1, mat, n=8):
    pts = [(cx + r*math.cos(2*math.pi*(k+0.5)/n), cz + r*math.sin(2*math.pi*(k+0.5)/n)) for k in range(n)]
    for k in range(n):
        (xa, za), (xb, zb) = pts[k], pts[(k+1) % n]
        mx, mz = (xa+xb)/2 - cx, (za+zb)/2 - cz
        face([(xa, y0, za), (xb, y0, zb), (xb, y1, zb), (xa, y1, za)], mat, (mx, 0, mz))
def column(cx, cz, hx=1.0, hz=1.0, clip=None):
    # hx/hz: 1 = full, otherwise the column is clipped by a wall plane (pilaster)
    def b(rw, y0, y1, mat):
        x0, x1, z0, z1 = cx-rw, cx+rw, cz-rw, cz+rw
        if clip:
            x0, x1, z0, z1 = max(x0, clip[0]), min(x1, clip[1]), max(z0, clip[2]), min(z1, clip[3])
        box(x0, x1, y0, y1, z0, z1, mat)
    b(0.38, FLOOR, -0.95, 'arch')       # plinth
    if clip:
        b(0.25, -0.95, 0.5, 'main')     # flat pilaster shaft
    else:
        prism(cx, cz, 0.28, -0.95, 0.5, 'main')  # octagonal column shaft
    b(0.36, 0.5, 0.72, 'arch')          # capital
    b(0.3, 0.72, 2.0, 'main')           # impost, hidden in the vault above ~1.8
for cx, cz in COLUMNS:
    column(cx, cz)
# pilasters on the walls under every transverse arch
clip = (IX0, IX1, IZ0, IZ1)
for u in (1.5, 4.5):
    for side in 'SNWE':
        s = SIDES[side]
        cx, cz = (u, s['inner']) if s['axis'] == 'x' else (s['inner'], u)
        if any(a-0.4 < u < b+0.4 for a, b in door_spans(side)):
            continue
        column(cx, cz, clip=clip)

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)


bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new('crypt_3x3')
bm.to_mesh(me); bm.free()
for name in ['main', 'flagstone', 'arch', 'floor']:
    m = bpy.data.materials.new(name)
    me.materials.append(m)
ob = bpy.data.objects.new('crypt_3x3', me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=3.0)
bpy.ops.object.mode_set(mode='OBJECT')
print('verts', len(me.vertices), 'faces', len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
