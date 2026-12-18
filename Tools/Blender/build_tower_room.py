# Builds the two-storey round tower: 3x3 cells, open centre, spiral stair along the wall,
# a half-collapsed landing at the upper door. Run:
#   blender -b --factory-startup -P build_tower_room.py -- <out.blend> [collider]
# With "collider" it builds the physics mesh: a smooth ramp instead of the steps, no raised floor ring.
# Coordinates are written in Unity space of the UPPER room (cell (0,0) centre = origin, y up,
# upper floor at -1.2, lower floor at -5.2 = one dungeon floor (4 m) below) and converted to the
# Blender frame of fort_corridors.fbx: (bx, by, bz) = (-ux, -uz, uy).
import bpy, bmesh, math, sys, random
from mathutils import Vector, Matrix

OUT = sys.argv[sys.argv.index('--') + 1]
COLLIDER = 'collider' in sys.argv[sys.argv.index('--') + 2:]
NAME = 'tower_3x3_collider' if COLLIDER else 'tower_3x3'
random.seed(7)

FLOOR_STEP = 4.0                      # distance between dungeon floors (FloorGenerator.levelY)
UP_FLOOR = -1.2                       # corridor floor height relative to the room pivot
LOW_FLOOR = UP_FLOOR - FLOOR_STEP
C = (3.0, 3.0)                        # tower centre (middle of the 3x3 footprint)
R = 4.25                              # inner wall radius
R_OUT = 4.5                           # outer skin radius (touches the footprint sides)
T_BOUND = 4.5                         # distance from the centre to the footprint side
SPRING = 2.0                          # dome springing (above the upper door crown 1.797)
CROWN = 2.65                          # dome crown (next floor's floor is at 2.8)
ROOF = 2.75
SEG = 112                             # angular resolution of the round walls

# corridor opening profile, measured on fort_corridors.fbx (2ex_straight end section)
PROFILE = [(1.25, 0.855), (0.994, 1.36), (0.485, 1.709), (0.0, 1.797)]
HALF = 1.25
FRAME = 0.2                           # width of the arch frame around a doorway
FRAME_DEPTH = 0.08

# doors: (angle of the outward direction in degrees, level offset): 0 = upper floor, -4 = lower
DOORS = [(180, 0.0),                                  # upper door -> landing
         (270, -FLOOR_STEP), (0, -FLOOR_STEP), (180, -FLOOR_STEP)]  # lower: south, east, west

# stair: from the landing (STAIR_TOP deg) down to STAIR_BOTTOM deg, against the wall
STAIR_TOP, STAIR_BOTTOM = 145.0, 25.0
STAIR_IN = 2.85
RISERS = 20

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
    # Newell normal, robust for ngons
    n = Vector((0, 0, 0))
    for i, a in enumerate(vs):
        b = vs[(i + 1) % len(vs)]
        n.x += (a.co.y - b.co.y) * (a.co.z + b.co.z)
        n.y += (a.co.z - b.co.z) * (a.co.x + b.co.x)
        n.z += (a.co.x - b.co.x) * (a.co.y + b.co.y)
    if n.dot(U2B(normal)) < 0:
        vs.reverse()
    try:
        f = bm.faces.new(vs)
        f.material_index = MATS[mat]
    except ValueError:
        pass

def polar(r, deg, y):
    a = math.radians(deg)
    return (C[0] + r * math.cos(a), y, C[1] + r * math.sin(a))

def radial(deg, sign=1):
    a = math.radians(deg)
    return (sign * math.cos(a), 0, sign * math.sin(a))

# ---------------------------------------------------------------- opening profiles
def arch_h(u):
    u = abs(u)
    for (a, ha), (b, hb) in zip(PROFILE, PROFILE[1:]):
        if b <= u <= a:
            t = (a - u) / (a - b)
            return ha + (hb - ha) * t
    return PROFILE[-1][1]

INNER_US = sorted({s * p[0] for p in PROFILE for s in (1, -1)})          # passage profile breakpoints

def frame_point(u, h):
    """Offset a point of the passage profile outwards by FRAME (radially from the arch centre)."""
    if h <= PROFILE[0][1] + 1e-6:
        return (math.copysign(HALF + FRAME, u), h)
    d = Vector((u, h - PROFILE[0][1] * 0.6)).normalized()
    return (u + d.x * FRAME, h + d.y * FRAME)

RING_IN = [(-HALF, UP_FLOOR)] + [(u, arch_h(u)) for u in INNER_US] + [(HALF, UP_FLOOR)]
RING_OUT = [frame_point(u, h) for u, h in RING_IN]
OUT_TOP = sorted((u, h) for u, h in RING_OUT if h > PROFILE[0][1] - 1e-6)   # top outline of the framed hole

def frame_h(u):
    pts = OUT_TOP
    if u <= pts[0][0]:
        return pts[0][1]
    for (a, ha), (b, hb) in zip(pts, pts[1:]):
        if a <= u <= b:
            return ha + (hb - ha) * (u - a) / (b - a) if b > a else ha
    return pts[-1][1]

def door_frame(phi):
    """World point for door at angle phi: lateral u, height h, distance t from the centre."""
    a = math.radians(phi)
    d = (math.cos(a), math.sin(a))
    l = (-math.sin(a), math.cos(a))
    return lambda u, h, t: (C[0] + d[0] * t + l[0] * u, h, C[1] + d[1] * t + l[1] * u)

# ---------------------------------------------------------------- round wall with holes
def round_wall(radius, y0, y1, holes, facing_in, mat='main'):
    """holes: list of (phi, level, half_width, top(u)); bottom of a hole = floor of its level."""
    angles = {360.0 * i / SEG for i in range(SEG)}
    for phi, lvl, hw, top, us in holes:
        for u in us + [-hw, hw]:
            angles.add((phi + math.degrees(math.asin(u / radius))) % 360)
    angles = sorted(angles)
    angles.append(angles[0] + 360)
    for a0, a1 in zip(angles, angles[1:]):
        mid = (a0 + a1) / 2
        spans = [(y0, y0, y1, y1)]            # (bottom at a0, bottom at a1, top at a0, top at a1)
        for phi, lvl, hw, top, us in holes:
            dm = ((mid - phi + 180) % 360) - 180
            if abs(dm) >= 90 or abs(radius * math.sin(math.radians(dm))) >= hw - 1e-6:
                continue
            u0 = radius * math.sin(math.radians(((a0 - phi + 180) % 360) - 180))
            u1 = radius * math.sin(math.radians(((a1 - phi + 180) % 360) - 180))
            lo = UP_FLOOR + lvl
            h0, h1 = top(u0) + lvl, top(u1) + lvl
            new = []
            for b0, b1, t0, t1 in spans:
                if max(t0, t1) <= lo or min(b0, b1) >= max(h0, h1):
                    new.append((b0, b1, t0, t1))
                    continue
                if lo > min(b0, b1):
                    new.append((b0, b1, lo, lo))
                if max(h0, h1) < min(t0, t1):
                    new.append((h0, h1, t0, t1))
            spans = new
        for b0, b1, t0, t1 in spans:
            if t0 - b0 < 1e-6 and t1 - b1 < 1e-6:
                continue
            face([polar(radius, a0, b0), polar(radius, a1, b1), polar(radius, a1, t1), polar(radius, a0, t0)],
                 mat, radial(mid, -1 if facing_in else 1))

# inner wall: holes are the framed outline, outer skin: holes are the passage profile
inner_holes = [(phi, lvl, HALF + FRAME, frame_h, [u for u, _ in OUT_TOP]) for phi, lvl in DOORS]
outer_holes = [(phi, lvl, HALF, arch_h, INNER_US) for phi, lvl in DOORS]
round_wall(R, LOW_FLOOR, SPRING, inner_holes, facing_in=True)
round_wall(R_OUT, LOW_FLOOR, ROOF, outer_holes, facing_in=False)

# ---------------------------------------------------------------- doorways
T_CHORD = math.sqrt(R * R - HALF * HALF)     # where the doorway floor meets the round floor
DOOR_HALF_DEG = math.degrees(math.asin(HALF / R))

def floor_edge_r(deg, level):
    """Outer radius of a round floor at this angle: the wall, or the chord across a doorway of that level."""
    for phi, lvl in DOORS:
        d = ((deg - phi + 180) % 360) - 180
        if lvl == level and abs(d) <= DOOR_HALF_DEG + 1e-6:
            return T_CHORD / math.cos(math.radians(d))
    return R

def floor_angles(level, step):
    angs = {step * i for i in range(int(round(360 / step)))}
    for phi, lvl in DOORS:
        if lvl == level:
            angs |= {(phi - DOOR_HALF_DEG) % 360, (phi + DOOR_HALF_DEG) % 360}
    angs = sorted(angs)
    return list(zip(angs, angs[1:] + [angs[0] + 360]))

for phi, lvl in DOORS:
    P = door_frame(phi)
    fl = UP_FLOOR + lvl
    t_frame = math.sqrt(R * R - (HALF + FRAME) ** 2) - FRAME_DEPTH
    a = math.radians(phi)
    inward = (-math.cos(a), 0, -math.sin(a))
    # passage: floor, jambs, soffit from the footprint side to the frame plane
    face([P(-HALF, fl, T_CHORD), P(HALF, fl, T_CHORD), P(HALF, fl, T_BOUND), P(-HALF, fl, T_BOUND)], 'floor', UP)
    for u in (-HALF, HALF):
        lat = P(-math.copysign(1, u), 0, 0)
        face([P(u, fl, t_frame), P(u, fl, T_BOUND), P(u, PROFILE[0][1] + lvl, T_BOUND), P(u, PROFILE[0][1] + lvl, t_frame)],
             'main', (lat[0] - C[0], 0, lat[2] - C[1]))
    for u0, u1 in zip(INNER_US, INNER_US[1:]):
        face([P(u0, arch_h(u0) + lvl, t_frame), P(u1, arch_h(u1) + lvl, t_frame),
              P(u1, arch_h(u1) + lvl, T_BOUND), P(u0, arch_h(u0) + lvl, T_BOUND)], 'main', DOWN)
    # arch frame: front ring and its outer reveal running back to the curved wall
    for (ua, ha), (ub, hb), (oa, ga), (ob, gb) in zip(RING_IN, RING_IN[1:], RING_OUT, RING_OUT[1:]):
        face([P(ua, ha + lvl, t_frame), P(ub, hb + lvl, t_frame), P(ob, gb + lvl, t_frame), P(oa, ga + lvl, t_frame)],
             'arch', inward)
        for (u0, h0), (u1, h1) in [((oa, ga), (ob, gb))]:
            if abs(u0) >= HALF + FRAME - 1e-6 and abs(u1) >= HALF + FRAME - 1e-6 and u0 == u1:
                side = P(math.copysign(1, u0), 0, 0)
                nrm = (side[0] - C[0], 0, side[2] - C[1])
            else:
                mid = P((u0 + u1) / 2, 0, 0)
                nrm = (0, 1, 0) if (h0 + h1) / 2 > 0 else (mid[0] - C[0], 0, mid[2] - C[1])
            face([P(u0, h0 + lvl, t_frame), P(u1, h1 + lvl, t_frame),
                  P(u1, h1 + lvl, math.sqrt(R * R - u1 * u1)), P(u0, h0 + lvl, math.sqrt(R * R - u0 * u0))],
                 'arch', nrm)

# ---------------------------------------------------------------- lower floor
RINGS = [0.0, 0.8, 1.6, 2.4, 3.2, None]
for r0, r1 in zip(RINGS, RINGS[1:]):
    mat = 'flagstone' if r1 is not None and r1 <= 1.6 + 1e-6 else 'floor'
    for a0, a1 in floor_angles(-FLOOR_STEP, 720.0 / SEG):
        e0 = r1 if r1 is not None else floor_edge_r(a0, -FLOOR_STEP)
        e1 = r1 if r1 is not None else floor_edge_r(a1, -FLOOR_STEP)
        face([polar(r0, a0, LOW_FLOOR), polar(e0, a0, LOW_FLOOR), polar(e1, a1, LOW_FLOOR), polar(r0, a1, LOW_FLOOR)], mat, UP)
# a ring of arch stone around the flagstone disc
for i in range(0 if COLLIDER else SEG // 2):
    a0, a1 = 720.0 * i / SEG, 720.0 * (i + 1) / SEG
    face([polar(1.6, a0, LOW_FLOOR + 0.04), polar(1.75, a0, LOW_FLOOR + 0.04),
          polar(1.75, a1, LOW_FLOOR + 0.04), polar(1.6, a1, LOW_FLOOR + 0.04)], 'arch', UP)
    face([polar(1.75, a0, LOW_FLOOR), polar(1.75, a1, LOW_FLOOR), polar(1.75, a1, LOW_FLOOR + 0.04),
          polar(1.75, a0, LOW_FLOOR + 0.04)], 'arch', radial((a0 + a1) / 2))
    face([polar(1.6, a0, LOW_FLOOR), polar(1.6, a1, LOW_FLOOR), polar(1.6, a1, LOW_FLOOR + 0.04),
          polar(1.6, a0, LOW_FLOOR + 0.04)], 'arch', radial((a0 + a1) / 2, -1))

# ---------------------------------------------------------------- dome, cornice, roof
DR = [R * k / 10 for k in range(11)]
def dome_h(r):
    return SPRING + (CROWN - SPRING) * math.sqrt(max(0.0, 1 - (r / R) ** 2))
for r0, r1 in zip(DR, DR[1:]):
    for i in range(SEG // 2):
        a0, a1 = 720.0 * i / SEG, 720.0 * (i + 1) / SEG
        face([polar(r0, a0, dome_h(r0)), polar(r1, a0, dome_h(r1)), polar(r1, a1, dome_h(r1)), polar(r0, a1, dome_h(r0))],
             'main', DOWN)
for i in range(SEG // 2):
    a0, a1 = 720.0 * i / SEG, 720.0 * (i + 1) / SEG
    rc = R - 0.15
    face([polar(rc, a0, SPRING - 0.2), polar(rc, a1, SPRING - 0.2), polar(rc, a1, SPRING), polar(rc, a0, SPRING)],
         'arch', radial((a0 + a1) / 2, -1))
    face([polar(R, a0, SPRING - 0.2), polar(R, a1, SPRING - 0.2), polar(rc, a1, SPRING - 0.2), polar(rc, a0, SPRING - 0.2)],
         'arch', DOWN)
    face([polar(0, a0, ROOF), polar(R_OUT, a0, ROOF), polar(R_OUT, a1, ROOF)], 'main', UP)

# ---------------------------------------------------------------- spiral stair
step_deg = (STAIR_TOP - STAIR_BOTTOM) / (RISERS - 1)
for k in range(RISERS - 1):
    a0 = STAIR_BOTTOM + k * step_deg
    a1 = a0 + step_deg
    top = LOW_FLOOR + (k + 1) * (FLOOR_STEP / RISERS)
    bot = max(LOW_FLOOR, top - 0.55)
    ri, ro = STAIR_IN + random.uniform(-0.04, 0.04), R + 0.05
    if COLLIDER:
        continue                      # the random call above keeps the rubble identical in both meshes
    face([polar(ri, a0, top), polar(ro, a0, top), polar(ro, a1, top), polar(ri, a1, top)], 'floor', UP)
    face([polar(ri, a0, bot), polar(ri, a1, bot), polar(ro, a1, bot), polar(ro, a0, bot)], 'main', DOWN)
    face([polar(ri, a0, bot), polar(ri, a1, bot), polar(ri, a1, top), polar(ri, a0, top)], 'main', radial((a0 + a1) / 2, -1))
    # riser faces the way down, the back face the way up (both tangential)
    face([polar(ri, a0, bot), polar(ro, a0, bot), polar(ro, a0, top), polar(ri, a0, top)], 'arch', radial(a0 - 90))
    face([polar(ri, a1, bot), polar(ro, a1, bot), polar(ro, a1, top), polar(ri, a1, top)], 'main', radial(a1 + 90))
    # nosing
    face([polar(ri - 0.05, a0, top - 0.06), polar(ri - 0.05, a1, top - 0.06), polar(ri - 0.05, a1, top), polar(ri - 0.05, a0, top)],
         'arch', radial((a0 + a1) / 2, -1))

if COLLIDER:
    # ramp through the front edges of the steps, from the lower floor to the landing
    ramp_start = STAIR_BOTTOM - step_deg
    n_seg = 96
    ramp = []
    for i in range(n_seg + 1):
        h = LOW_FLOOR + FLOOR_STEP * i / n_seg
        ramp.append((ramp_start + (STAIR_TOP - ramp_start) * i / n_seg, h, max(LOW_FLOOR, h - 0.65)))
    ri, ro = STAIR_IN, R + 0.05
    for (a0, h0, b0), (a1, h1, b1) in zip(ramp, ramp[1:]):
        face([polar(ri, a0, h0), polar(ro, a0, h0), polar(ro, a1, h1), polar(ri, a1, h1)], 'floor', UP)
        face([polar(ri, a0, b0), polar(ri, a1, b1), polar(ri, a1, h1), polar(ri, a0, h0)], 'main', radial((a0 + a1) / 2, -1))
        if b1 > LOW_FLOOR:
            face([polar(ri, a0, b0), polar(ri, a1, b1), polar(ro, a1, b1), polar(ro, a0, b0)], 'main', DOWN)
    a1, h1, b1 = ramp[-1]
    face([polar(ri, a1, b1), polar(ro, a1, b1), polar(ro, a1, h1), polar(ri, a1, h1)], 'main', radial(a1 + 90))

# ---------------------------------------------------------------- half-collapsed landing
LAND_T = 0.4
wall_angs = sorted(set(range(int(STAIR_TOP), 201, 5)) | {180 - DOOR_HALF_DEG, 180 + DOOR_HALF_DEG})
outline = ([(floor_edge_r(a, 0.0), a) for a in wall_angs] +                     # along the wall
           [(3.9, 196), (3.55, 200), (3.25, 192), (2.95, 195), (2.75, 186)] +  # broken edge
           [(2.7, 176), (2.82, 166), (2.68, 156), (STAIR_IN, STAIR_TOP)])      # inner edge
top_pts = [polar(r, a, UP_FLOOR) for r, a in outline]
bot_pts = [polar(r, a, UP_FLOOR - LAND_T - (0.12 if a > 185 and r < R else 0)) for r, a in outline]
face(top_pts, 'floor', UP)
face(bot_pts, 'main', DOWN)
n = len(outline)
AREA_SIGN = 1 if sum(top_pts[i][0] * top_pts[(i + 1) % len(top_pts)][2] - top_pts[(i + 1) % len(top_pts)][0] * top_pts[i][2] for i in range(len(top_pts))) < 0 else -1
for i in range(n):
    j = (i + 1) % n
    ra, aa = outline[i]
    rb, ab = outline[j]
    pa, pb = top_pts[i], top_pts[j]
    edge = Vector((pb[0] - pa[0], 0, pb[2] - pa[2]))
    nrm = Vector((edge.z, 0, -edge.x)) * AREA_SIGN      # outward normal of the landing outline
    face([bot_pts[i], bot_pts[j], top_pts[j], top_pts[i]], 'main', tuple(nrm))

def obox(center, size, yaw=0.0, tilt=(0.0, 0.0), mat='main'):
    """Oriented box in Unity space; yaw/tilt in degrees."""
    hx, hy, hz = (s / 2 for s in size)
    m = Matrix.Rotation(math.radians(yaw), 3, 'Y') @ Matrix.Rotation(math.radians(tilt[0]), 3, 'X') @ Matrix.Rotation(math.radians(tilt[1]), 3, 'Z')
    cs = [Vector(center) + m @ Vector((sx * hx, sy * hy, sz * hz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ctr = Vector(center)
    for q in quads:
        pts = [tuple(cs[i]) for i in q]
        m_ = sum((cs[i] for i in q), Vector()) / 4 - ctr
        face(pts, mat, tuple(m_))

# corbels under the landing (the southern one broke off with the floor)
for a, length in [(152, 0.75), (170, 0.75), (190, 0.3)]:
    for y0, y1, l in [(UP_FLOOR - LAND_T - 0.35, UP_FLOOR - LAND_T, length), (UP_FLOOR - LAND_T - 0.7, UP_FLOOR - LAND_T - 0.35, length * 0.6)]:
        r_mid = R - l / 2 + 0.05
        p = polar(r_mid, a, (y0 + y1) / 2)
        obox(p, (l + 0.1, y1 - y0, 0.4), yaw=-a, mat='arch')

# rubble of the collapsed part lying on the lower floor
for _ in range(9):
    a = random.uniform(198, 232)
    r = random.uniform(2.9, 4.0)
    s = random.uniform(0.25, 0.6)
    size = (s * random.uniform(0.9, 1.6), s * random.uniform(0.5, 0.9), s * random.uniform(0.8, 1.3))
    c = polar(r, a, LOW_FLOOR + size[1] * 0.35)
    obox(c, size, yaw=random.uniform(0, 360), tilt=(random.uniform(-15, 15), random.uniform(-15, 15)),
         mat=random.choice(['main', 'floor', 'arch']))
# a broken slab leaning against the wall
obox(polar(3.85, 214, LOW_FLOOR + 0.55), (1.3, 0.3, 0.9), yaw=-214 + 90, tilt=(0, 55), mat='floor')

# ---------------------------------------------------------------- finish
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')
bpy.ops.wm.read_factory_settings(use_empty=True)
me = bpy.data.meshes.new(NAME)
bm.to_mesh(me)
bm.free()
for name in ['main', 'flagstone', 'arch', 'floor']:
    me.materials.append(bpy.data.materials.new(name))
ob = bpy.data.objects.new(NAME, me)
bpy.context.scene.collection.objects.link(ob)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.cube_project(cube_size=3.0)
bpy.ops.object.mode_set(mode='OBJECT')
print('verts', len(me.vertices), 'faces', len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
