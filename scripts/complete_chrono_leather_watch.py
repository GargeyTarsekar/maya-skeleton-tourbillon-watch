"""Completion Pass: Twin Chronograph Pushers, Padded Stitched Leather Strap,
Folding Deployment Clasp & Exhibition Sapphire Caseback
for the Luxury Mechanical Skeleton Tourbillon Chronograph (Maya 2024 + Arnold).

Opens SkeletonWatch_Tourbillon_Lookdev_FINAL.ma, adds:
  - Pushers_GRP : 2 o'clock (+30 deg) & 4 o'clock (-30 deg) stepped chronograph pushers
  - Strap_GRP   : Padded domed leather closed-loop strap, curved spring-bar wraps,
                  2 leather keeper loops, 5 recessed oval sizing holes & perimeter stitching
  - Clasp_GRP   : Curved folding deployment clasp with twin release buttons & inner blades
  - Caseback_GRP: 6-notch threaded caseback ring, 6 screws, rear sapphire & gold/steel rotor
Adds UV-free Mat_Leather_Strap & Mat_Stitch_Thread Arnold PBR shaders, grounds cleanly at
Y = 0.0, verifies 0 on lambert1 & aiOpaque=0 on both crystals, and saves
SkeletonWatch_Tourbillon_COMPLETE.ma.
"""

from __future__ import annotations

import contextlib
import math
import os
import sys
from typing import Sequence

import maya.api.OpenMaya as om
import maya.cmds as cmds

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

SRC_SCENE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes", "SkeletonWatch_Tourbillon_Lookdev_FINAL.ma")
DST_SCENE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes", "SkeletonWatch_Tourbillon_COMPLETE.ma")
RENDER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders", "chrono")

SCENE_ROOT = "Watch_ROOT"


def log(msg: str) -> None:
    print(msg, flush=True)


@contextlib.contextmanager
def suspend_refresh():
    cmds.refresh(suspend=True)
    try:
        yield
    finally:
        cmds.refresh(suspend=False)


def clean_name(name: str) -> str:
    cleaned = "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"W_{cleaned}"
    return cleaned


def safe_set_attr(node: str, attr: str, *args, **kwargs) -> bool:
    if not cmds.objExists(node):
        return False
    if not cmds.attributeQuery(attr, node=node, exists=True):
        return False
    cmds.setAttr(f"{node}.{attr}", *args, **kwargs)
    return True


def safe_parent(child: str, parent: str) -> str:
    if not parent:
        return child
    cur = cmds.listRelatives(child, parent=True, fullPath=True) or []
    tgt_full = cmds.ls(parent, long=True)[0]
    if cur and cur[0] == tgt_full:
        return cmds.ls(child, long=True)[0]
    return cmds.parent(child, parent, relative=True)[0]


def ensure_group(name: str, parent: str | None = None) -> str:
    name = clean_name(name)
    if parent:
        existing = [
            c
            for c in (cmds.listRelatives(parent, children=True, fullPath=True) or [])
            if c.split("|")[-1] == name
        ]
        if existing:
            cmds.delete(existing)
        return cmds.group(empty=True, name=name, parent=parent)
    if cmds.objExists(name):
        cmds.delete(name)
    return cmds.group(empty=True, name=name)


def set_srt(
    node: str,
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> None:
    cmds.setAttr(f"{node}.translate", float(pos[0]), float(pos[1]), float(pos[2]), type="double3")
    cmds.setAttr(f"{node}.rotate", float(rot[0]), float(rot[1]), float(rot[2]), type="double3")
    cmds.setAttr(f"{node}.scale", float(scale[0]), float(scale[1]), float(scale[2]), type="double3")


def instance_template(
    tmpl: str,
    name: str,
    parent: str,
    pos: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> str:
    inst = cmds.instance(tmpl, name=clean_name(name))[0]
    inst = safe_parent(inst, parent)
    safe_set_attr(inst, "visibility", 1)
    set_srt(inst, pos=pos, rot=rot, scale=scale)
    return inst


def aim_rotation(pos: Sequence[float], target: Sequence[float]) -> tuple[float, float, float]:
    dx = target[0] - pos[0]
    dy = target[1] - pos[1]
    dz = target[2] - pos[2]
    horiz = math.hypot(dx, dz)
    yaw = math.degrees(math.atan2(-dx, -dz))
    pitch = math.degrees(math.atan2(dy, max(1e-6, horiz)))
    return (pitch, yaw, 0.0)


# ===========================================================================
# HARDSURFACE PRIMITIVES & UV-SAFE BEVEL HELPERS (.vtx SAFE)
# ===========================================================================


def _sanitize_uvs(node: str) -> None:
    vals = cmds.polyEditUV(f"{node}.map[:]", query=True) or []
    if not vals or any(math.isnan(v) or math.isinf(v) for v in vals):
        cmds.polyProjection(f"{node}.f[:]", type="Planar", md="y", constructionHistory=False)


def _bevel_node(node: str, offset: float, segments: int, min_dim: float) -> None:
    if offset <= 0.0:
        return
    safe_off = min(float(offset), max(0.002, min_dim * 0.22))
    if safe_off > 0.002:
        try:
            cmds.polyBevel3(
                node,
                offset=safe_off,
                offsetAsFraction=False,
                segments=segments,
                chamfer=True,
                constructionHistory=False,
            )
            _sanitize_uvs(node)
        except RuntimeError:
            pass


def poly_box(
    name: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    parent: str | None = None,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.014,
    segments: int = 2,
    soft_angle: float = 38.0,
) -> str:
    name = clean_name(name)
    sx, sy, sz = max(0.008, float(size[0])), max(0.008, float(size[1])), max(0.008, float(size[2]))
    node = cmds.polyCube(name=name, width=sx, height=sy, depth=sz, constructionHistory=False)[0]
    _bevel_node(node, bevel, segments, min(sx, sy, sz))
    cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    set_srt(node, pos=center, rot=rot)
    if parent:
        node = safe_parent(node, parent)
    return node


def poly_cyl(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    height: float,
    parent: str | None = None,
    sx: int = 24,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.010,
    segments: int = 2,
    soft_angle: float = 42.0,
) -> str:
    name = clean_name(name)
    r, h = max(0.006, float(radius)), max(0.006, float(height))
    node = cmds.polyCylinder(
        name=name, radius=r, height=h, subdivisionsX=sx, subdivisionsY=1, subdivisionsCaps=1, constructionHistory=False
    )[0]
    _bevel_node(node, bevel, segments, min(r, h))
    cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    set_srt(node, pos=center, rot=rot)
    if parent:
        node = safe_parent(node, parent)
    return node


def poly_sphere(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    parent: str | None = None,
    sx: int = 16,
    sy: int = 12,
) -> str:
    name = clean_name(name)
    node = cmds.polySphere(name=name, radius=max(0.004, float(radius)), subdivisionsX=sx, subdivisionsY=sy, constructionHistory=False)[0]
    cmds.polySoftEdge(node, angle=70.0, constructionHistory=False)
    set_srt(node, pos=center)
    if parent:
        node = safe_parent(node, parent)
    return node


def create_mesh_openmaya(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    parent: str | None = None,
    bevel: float = 0.0,
    segments: int = 2,
    soft_angle: float = 38.0,
    min_dim: float = 0.20,
) -> str:
    name = clean_name(name)
    pts = om.MPointArray([om.MPoint(float(v[0]), float(v[1]), float(v[2])) for v in vertices])
    counts = om.MIntArray([len(f) for f in faces])
    connects = om.MIntArray([int(idx) for f in faces for idx in f])

    fn = om.MFnMesh()
    created = fn.create(pts, counts, connects)
    u_arr = om.MFloatArray([float(v[0] + v[2]) * 0.25 for v in vertices])
    v_arr = om.MFloatArray([float(v[1]) * 0.25 for v in vertices])
    fn.setUVs(u_arr, v_arr, "map1")
    fn.assignUVs(counts, connects, "map1")

    xform_obj = created if created.hasFn(om.MFn.kTransform) else om.MFnDagNode(created).parent(0)
    dag = om.MDagPath.getAPathTo(xform_obj)
    node = cmds.rename(dag.fullPathName(), name)
    if parent:
        node = safe_parent(node, parent)
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    if shapes:
        shp = cmds.rename(shapes[0], f"{name}Shape")
        cmds.sets(shp, edit=True, forceElement="initialShadingGroup")
    cmds.polyNormal(node, normalMode=2, userNormalMode=0, constructionHistory=False)
    if bevel > 0.002:
        _bevel_node(node, bevel, segments, min_dim)
    cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    return node


def create_extruded_x(
    name: str,
    profile_yz: Sequence[tuple[float, float]],
    x0: float,
    x1: float,
    parent: str | None = None,
    bevel: float = 0.014,
    segments: int = 2,
    soft_angle: float = 38.0,
) -> str:
    n = len(profile_yz)
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    for y, z in profile_yz:
        verts.append((float(x0), float(y), float(z)))
    for y, z in profile_yz:
        verts.append((float(x1), float(y), float(z)))

    area = sum(
        profile_yz[i][0] * profile_yz[(i + 1) % n][1] - profile_yz[(i + 1) % n][0] * profile_yz[i][1]
        for i in range(n)
    )
    ccw = list(range(n)) if area >= 0 else list(reversed(range(n)))
    x_pos = x1 >= x0
    for i in range(n):
        a, b = ccw[i], ccw[(i + 1) % n]
        faces.append([a, b, n + b, n + a] if x_pos else [b, a, n + a, n + b])
    if x_pos:
        faces.append(list(reversed(ccw)))
        faces.append([n + idx for idx in ccw])
    else:
        faces.append(ccw)
        faces.append([n + idx for idx in reversed(ccw)])
    return create_mesh_openmaya(
        name, verts, faces, parent=parent, bevel=bevel, segments=segments, soft_angle=soft_angle, min_dim=abs(x1 - x0)
    )


def create_prism_y(
    name: str,
    profile_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    parent: str | None = None,
    bevel: float = 0.012,
    segments: int = 2,
    soft_angle: float = 35.0,
) -> str:
    n = len(profile_xz)
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    for x, z in profile_xz:
        verts.append((float(x), float(y0), float(z)))
    for x, z in profile_xz:
        verts.append((float(x), float(y1), float(z)))

    area = sum(
        profile_xz[i][0] * profile_xz[(i + 1) % n][1] - profile_xz[(i + 1) % n][0] * profile_xz[i][1]
        for i in range(n)
    )
    ccw = list(range(n)) if area >= 0 else list(reversed(range(n)))
    y_pos = y1 >= y0
    for i in range(n):
        a, b = ccw[i], ccw[(i + 1) % n]
        faces.append([b, a, n + a, n + b] if y_pos else [a, b, n + b, n + a])
    if y_pos:
        faces.append(ccw)
        faces.append([n + idx for idx in reversed(ccw)])
    else:
        faces.append(list(reversed(ccw)))
        faces.append([n + idx for idx in ccw])
    return create_mesh_openmaya(
        name, verts, faces, parent=parent, bevel=bevel, segments=segments, soft_angle=soft_angle, min_dim=abs(y1 - y0)
    )


def create_loft_rings(
    name: str,
    rings: Sequence[Sequence[tuple[float, float, float]]],
    parent: str | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
    bevel: float = 0.0,
    segments: int = 2,
    soft_angle: float = 42.0,
) -> str:
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    rlen = len(rings[0])
    rids: list[list[int]] = []
    for ring in rings:
        row: list[int] = []
        for v in ring:
            verts.append((float(v[0]), float(v[1]), float(v[2])))
            row.append(len(verts) - 1)
        rids.append(row)
    for ri in range(len(rids) - 1):
        a, b = rids[ri], rids[ri + 1]
        for s in range(rlen):
            sn = (s + 1) % rlen
            faces.append([a[s], a[sn], b[sn], b[s]])
    if cap_start and rids:
        faces.append(list(reversed(rids[0])))
    if cap_end and rids:
        faces.append(list(rids[-1]))
    return create_mesh_openmaya(
        name, verts, faces, parent=parent, bevel=bevel, segments=segments, soft_angle=soft_angle, min_dim=0.16
    )


def create_revolved_profile(
    name: str,
    profile_ry: Sequence[tuple[float, float]],
    radial_segs: int = 72,
    parent: str | None = None,
    soft_angle: float = 42.0,
) -> str:
    n_prof = len(profile_ry)
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    area = sum(
        profile_ry[i][0] * profile_ry[(i + 1) % n_prof][1] - profile_ry[(i + 1) % n_prof][0] * profile_ry[i][1]
        for i in range(n_prof)
    )
    prof = list(profile_ry) if area >= 0 else list(reversed(profile_ry))
    rings: list[list[int]] = []
    for s in range(radial_segs):
        ang = 2.0 * math.pi * s / radial_segs
        ca, sa = math.cos(ang), math.sin(ang)
        row: list[int] = []
        for r, y in prof:
            verts.append((r * ca, float(y), r * sa))
            row.append(len(verts) - 1)
        rings.append(row)
    for s in range(radial_segs):
        r0 = rings[s]
        r1 = rings[(s + 1) % radial_segs]
        for p in range(n_prof):
            pn = (p + 1) % n_prof
            faces.append([r0[p], r0[pn], r1[pn], r1[p]])
    return create_mesh_openmaya(name, verts, faces, parent=parent, soft_angle=soft_angle)


# ===========================================================================
# 1. PART A: TWIN CHRONOGRAPH PUSHERS AT 2 O'CLOCK & 4 O'CLOCK (Pushers_GRP)
# ===========================================================================


def build_chrono_pushers(watch_grp: str) -> str:
    """Build 2 o'clock (+30 deg) & 4 o'clock (-30 deg) stepped bushings & beveled oval piston caps."""
    pushers_grp = ensure_group("Pushers_GRP", watch_grp)

    # Stadium / oval profile in YZ for piston cap (height=0.24 along Y, width=0.36 along Z)
    cap_yz: list[tuple[float, float]] = []
    r_cap_y = 0.12
    flat_half_z = 0.06  # total Z width = 2 * (0.06 + 0.12) = 0.36 cm, total Y height = 0.24 cm!
    n_arc = 8
    for i in range(n_arc + 1):
        a = -0.5 * math.pi + math.pi * (i / float(n_arc))
        cap_yz.append((r_cap_y * math.sin(a), flat_half_z + r_cap_y * math.cos(a)))
    for i in range(n_arc + 1):
        a = 0.5 * math.pi + math.pi * (i / float(n_arc))
        cap_yz.append((r_cap_y * math.sin(a), -flat_half_z + r_cap_y * math.cos(a)))

    # rotY=+30 -> radial (+cos30, 0, -sin30) = 2 o'clock; rotY=-30 -> (+cos30, 0, +sin30) = 4 o'clock
    for lbl, rot_y in (("02", 30.0), ("04", -30.0)):
        p_sub = ensure_group(f"Pusher_{lbl}_GRP", pushers_grp)
        set_srt(p_sub, pos=(0.0, 0.48, 0.0), rot=(0.0, rot_y, 0.0))

        # Flush chamfered case bushing base embedded into r=2.06..2.10 cm mid-case groove + stepped collar tube (extending +0.22 cm past wall)
        collar_prof = (
            (0.00, 1.98),
            (0.190, 1.98),
            (0.190, 2.13),
            (0.172, 2.16),
            (0.160, 2.16),
            (0.160, 2.24),
            (0.145, 2.255),
            (0.160, 2.27),
            (0.160, 2.32),
            (0.112, 2.32),
            (0.112, 2.30),
            (0.00, 2.30),
        )
        collar = create_revolved_profile(f"Pusher_{lbl}_Collar_M_SteelBrushed_GEO", collar_prof, radial_segs=36, parent=p_sub, soft_angle=38.0)
        # Rotate Y-axis revolved collar +90/-90 so local +Y maps along local +X radial pusher vector!
        set_srt(collar, rot=(0.0, 0.0, -90.0))

        # Fluted micro-collar detail ring around outer collar lip
        for fi in range(16):
            fa = math.radians(fi * (360.0 / 16.0))
            poly_box(
                f"Pusher_{lbl}_Flute_{fi:02d}_M_SteelPolished_GEO",
                (2.29, 0.162 * math.cos(fa), 0.162 * math.sin(fa)),
                (0.06, 0.022, 0.020),
                parent=p_sub,
                rot=(fi * (360.0 / 16.0), 0.0, 0.0),
                bevel=0.004,
                segments=2,
            )

        # Narrower inner piston stem (radius = 0.11 cm, x = 2.30..2.46)
        poly_cyl(
            f"Pusher_{lbl}_PistonStem_M_SteelPolished_GEO",
            (2.38, 0.0, 0.0),
            0.110,
            0.18,
            parent=p_sub,
            sx=28,
            rot=(0.0, 0.0, -90.0),
            bevel=0.008,
            segments=2,
        )

        # Beveled rectangular/oval piston cap (0.36 x 0.24 x 0.16 cm, slightly domed outer crown)
        create_extruded_x(
            f"Pusher_{lbl}_Cap_M_SteelPolished_GEO",
            cap_yz,
            2.44,
            2.60,
            parent=p_sub,
            bevel=0.018,
            segments=2,
            soft_angle=45.0,
        )
        # Slight domed button crown on cap outer face
        domed_yz = [(y * 0.78, z * 0.80) for y, z in cap_yz]
        create_extruded_x(
            f"Pusher_{lbl}_CapDome_M_SteelPolished_GEO",
            domed_yz,
            2.58,
            2.615,
            parent=p_sub,
            bevel=0.012,
            segments=2,
            soft_angle=55.0,
        )

    log("[Chrono-Pushers] Built 2 o'clock & 4 o'clock stepped collars, stems & beveled oval piston caps.")
    return pushers_grp


# ===========================================================================
# 2. PART B: PADDED STITCHED LEATHER STRAP & DEPLOYMENT CLASP
# ===========================================================================


def _bezier_zy(t: float, p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float]) -> tuple[float, float]:
    mt = 1.0 - t
    z = (mt**3) * p0[0] + 3.0 * (mt**2) * t * p1[0] + 3.0 * mt * (t**2) * p2[0] + (t**3) * p3[0]
    y = (mt**3) * p0[1] + 3.0 * (mt**2) * t * p1[1] + 3.0 * mt * (t**2) * p2[1] + (t**3) * p3[1]
    return (z, y)


def _sample_arm_arclen(
    p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float], samples: int = 500
) -> tuple[list[float], list[tuple[float, float]]]:
    pts = [_bezier_zy(i / float(samples), p0, p1, p2, p3) for i in range(samples + 1)]
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    return s, pts


def _eval_arm_at_s(s_arr: list[float], pts: list[tuple[float, float]], target_s: float) -> tuple[float, float, float, float]:
    target_s = max(0.0, min(s_arr[-1], target_s))
    lo, hi = 0, len(s_arr) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if s_arr[mid] <= target_s:
            lo = mid
        else:
            hi = mid
    ds = max(1e-8, s_arr[hi] - s_arr[lo])
    u = (target_s - s_arr[lo]) / ds
    z = pts[lo][0] * (1.0 - u) + pts[hi][0] * u
    y = pts[lo][1] * (1.0 - u) + pts[hi][1] * u

    i0 = max(0, lo - 2)
    i1 = min(len(pts) - 1, hi + 2)
    dz = pts[i1][0] - pts[i0][0]
    dy = pts[i1][1] - pts[i0][1]
    ln = max(1e-8, math.hypot(dz, dy))
    return (z, y, dz / ln, dy / ln)


def _adjust_lugs_for_220_width() -> None:
    """Widen lug bay to true 2.20 cm (22 mm) while embedding lug roots cleanly inside r=2.10 case."""
    if cmds.objExists("Lug_Horn_M_SteelPolished_GEO"):
        lug_mesh = "Lug_Horn_M_SteelPolished_GEO"
        n_verts = cmds.polyEvaluate(lug_mesh, vertex=True)
        for vi in range(n_verts):
            pt = cmds.xform(f"{lug_mesh}.vtx[{vi}]", query=True, worldSpace=False, translation=True)
            if pt[2] < -0.05:
                cmds.move(pt[0], pt[1], -0.28, f"{lug_mesh}.vtx[{vi}]", localSpace=True, absolute=True)

    for z_lbl in ("12", "06"):
        for x_sgn, x_lbl in ((-1.0, "L"), (1.0, "R")):
            lug_inst = f"Lug_{z_lbl}_{x_lbl}_INST"
            if cmds.objExists(lug_inst):
                ty = cmds.getAttr(f"{lug_inst}.translateY")
                tz = cmds.getAttr(f"{lug_inst}.translateZ")
                cmds.setAttr(f"{lug_inst}.translate", x_sgn * 1.24, ty, tz, type="double3")
        sb = f"SpringBar_{z_lbl}_M_SteelPolished_GEO"
        if cmds.objExists(sb):
            sx = cmds.getAttr(f"{sb}.scaleX")
            sz = cmds.getAttr(f"{sb}.scaleZ")
            cmds.setAttr(f"{sb}.scale", sx, 1.11, sz, type="double3")
        for x_sgn, x_lbl in ((-1.0, "L"), (1.0, "R")):
            col = f"SpringCollar_{z_lbl}_{x_lbl}_M_SteelPolished_GEO"
            if cmds.objExists(col):
                cy = cmds.getAttr(f"{col}.translateY")
                cz = cmds.getAttr(f"{col}.translateZ")
                cmds.setAttr(f"{col}.translate", x_sgn * 1.07, cy, cz, type="double3")


def _padded_leather_section(width: float, thickness: float) -> tuple[list[tuple[float, float]], float]:
    """Return closed 18-point (x, y_local) padded calfskin cross-section & height at stitch margin."""
    hw = 0.5 * width
    hh = 0.5 * thickness
    edge_h = hh * 0.56         # tapered edge welt height
    inset_x = max(0.24, hw - 0.24)  # padding crown rises inside stitch channel
    dome_y = hh + 0.045        # plump padded leather crown (+0.045 cm cushion height)
    stitch_surf_y = hh * 0.86

    # Perimeter clockwise in (x, y): bottom wrist face -> left edge -> stitch shelf -> domed crown -> right edge
    pts = [
        (-hw + 0.05, -hh),
        (-hw, -hh * 0.45),
        (-hw, edge_h * 0.45),
        (-hw + 0.06, stitch_surf_y),
        (-hw + 0.20, stitch_surf_y),
        (-inset_x * 0.65, dome_y * 0.90),
        (-inset_x * 0.28, dome_y * 0.98),
        (0.0, dome_y),
        (inset_x * 0.28, dome_y * 0.98),
        (inset_x * 0.65, dome_y * 0.90),
        (hw - 0.20, stitch_surf_y),
        (hw - 0.06, stitch_surf_y),
        (hw, edge_h * 0.45),
        (hw, -hh * 0.45),
        (hw - 0.05, -hh),
        (0.45 * hw, -hh),
        (0.0, -hh),
        (-0.45 * hw, -hh),
    ]
    return pts, stitch_surf_y


def _build_stitch_template(tmpl_grp: str) -> str:
    """Create beveled capsule waxed linen stitch (length=0.15 cm, radius=0.022 cm)."""
    tmpl = ensure_group("ContrastStitch_TMPL", tmpl_grp)
    cmds.setAttr(f"{tmpl}.visibility", 0)

    r = 0.022
    half_len = 0.075  # total capsule length = 0.15 cm
    prof_yz = []
    # Smooth stadium cross-section extruded around axis -> tapered beveled stitch pill
    for i in range(9):
        a = -0.5 * math.pi + math.pi * (i / 8.0)
        z = (half_len - r) + r * math.cos(a)
        y = r * math.sin(a)
        prof_yz.append((y, z))
    for i in range(9):
        a = 0.5 * math.pi + math.pi * (i / 8.0)
        z = -(half_len - r) + r * math.cos(a)
        y = r * math.sin(a)
        prof_yz.append((y, z))

    # Build 3D capsule-like stitch (width=0.044, height=0.040, length=0.150) using loft rings along Z
    rings: list[list[tuple[float, float, float]]] = []
    nz = 8
    for iz in range(nz + 1):
        t = iz / float(nz)
        z = -half_len + (2.0 * half_len) * t
        # Round ends into hemispherical radius at tips
        dz_tip = max(0.0, abs(z) - (half_len - r))
        rad = r * math.sqrt(max(0.02, 1.0 - (dz_tip / r) ** 2))
        ring = []
        for s in range(10):
            ang = 2.0 * math.pi * s / 10.0
            ring.append((rad * 0.92 * math.cos(ang), rad * 0.85 * math.sin(ang), z))
        rings.append(ring)
    create_loft_rings("Stitch_Capsule_M_Stitch_GEO", rings, parent=tmpl, cap_start=True, cap_end=True, soft_angle=70.0)
    return tmpl


def _build_lug_springbar_wrap(strap_grp: str, z_sign: float, lbl: str) -> None:
    """Build flush curved lug bolster + spring-bar leather sleeve (width=2.16 cm, zero gap at case/lugs)."""
    # Width 2.16 cm fits cleanly inside the 2.20 cm lug bay while wrapping around Z=+-2.34, Y=0.14
    rings: list[list[tuple[float, float, float]]] = []
    nx = 12
    for ix in range(nx + 1):
        xx = -1.08 + 2.16 * (ix / float(nx))
        r_in = 2.085
        z_case = math.sqrt(max(0.1, r_in * r_in - xx * xx))
        arch_y = 0.035 * (1.0 - (xx / 1.08) ** 2)
        # Lofted cross-section tightly hugging curved r=2.09 case cylinder -> wrapped around spring bar Z=+-2.34
        ring = [
            (xx, 0.08, z_sign * z_case),
            (xx, 0.44 + arch_y, z_sign * z_case),
            (xx, 0.36 + arch_y, z_sign * (0.45 * z_case + 0.55 * 2.34)),
            (xx, 0.29 + arch_y, z_sign * 2.48),
            (xx, 0.08, z_sign * 2.50),
            (xx, -0.02, z_sign * 2.34),
            (xx, 0.03, z_sign * (0.5 * z_case + 0.5 * 2.34)),
        ]
        rings.append(ring)

    create_loft_rings(
        f"Strap_LugWrap_{lbl}_M_Leather_GEO",
        rings,
        parent=strap_grp,
        cap_start=True,
        cap_end=True,
        bevel=0.0,
        segments=2,
        soft_angle=45.0,
    )


def build_strap_and_clasp(watch_grp: str, tmpl_grp: str) -> tuple[str, str]:
    """Build padded dark leather strap loop, keeper loops, 5 sizing holes, contrast stitches & deployment clasp."""
    _adjust_lugs_for_220_width()

    strap_grp = ensure_group("Strap_GRP", watch_grp)
    clasp_grp = ensure_group("Clasp_GRP", watch_grp)
    stitch_tmpl = _build_stitch_template(tmpl_grp)

    # 1. Flush curved spring-bar lug wraps at 12 o'clock (-Z) and 6 o'clock (+Z)
    _build_lug_springbar_wrap(strap_grp, -1.0, "12")
    _build_lug_springbar_wrap(strap_grp, 1.0, "06")

    # 2. Smooth Closed Oval Curve in Y-Z plane (spring bar Z=+-2.35 -> bottom clasp Y=-5.60, Z=0.0)
    p0 = (2.34, 0.145)
    p1 = (4.12, -0.78)
    p2 = (3.55, -5.00)
    p3 = (1.58, -5.44)
    s_arr, pts = _sample_arm_arclen(p0, p1, p2, p3, samples=500)
    arm_len = s_arr[-1]

    stitches_grp = ensure_group("Strap_Stitching_GRP", strap_grp)
    stitch_pitch = 0.220
    n_samples = 46

    for arm_lbl, z_sign in (("06", 1.0), ("12", -1.0)):
        # A) Continuous Lofted Padded Leather Strap Arm (tapering 2.18 -> 1.80 cm width, 0.38 -> 0.26 cm thickness)
        # Continue slightly past p3 into clasp aperture (+0.30 cm) for airtight seating
        strap_rings: list[list[tuple[float, float, float]]] = []
        for si in range(n_samples + 1):
            t = si / float(n_samples)
            s_val = t * arm_len
            z_c, y_c, tz, ty = _eval_arm_at_s(s_arr, pts, s_val)
            w = 2.18 * (1.0 - t) + 1.80 * t
            thk = 0.38 * (1.0 - t) + 0.26 * t

            if z_sign < 0.0:
                z_c = -z_c
                t_z, t_y = tz, -ty
            else:
                t_z, t_y = tz, ty

            # Outward normal in YZ
            ny, nz = t_z, -t_y
            sec, _ = _padded_leather_section(w, thk)
            ring: list[tuple[float, float, float]] = []
            for lx, ly in sec:
                ring.append((lx, y_c + ly * ny, z_c + ly * nz))
            strap_rings.append(ring)

        create_loft_rings(
            f"Strap_Arm_{arm_lbl}_M_Leather_GEO",
            strap_rings,
            parent=strap_grp,
            cap_start=True,
            cap_end=True,
            soft_angle=48.0,
        )

        # B) Procedural Contrast Stitching along Left & Right Edges (0.22 cm pitch, 0.16 cm inset, +0.02 cm proud)
        n_stitches = int((arm_len - 0.36) / stitch_pitch)
        for ki in range(n_stitches):
            s_val = 0.24 + ki * stitch_pitch
            t = min(1.0, s_val / arm_len)
            z_c, y_c, tz, ty = _eval_arm_at_s(s_arr, pts, s_val)
            w = 2.18 * (1.0 - t) + 1.80 * t
            thk = 0.38 * (1.0 - t) + 0.26 * t
            _, surf_y = _padded_leather_section(w, thk)

            if z_sign < 0.0:
                z_c = -z_c
                t_z, t_y = tz, -ty
            else:
                t_z, t_y = tz, ty

            ny, nz = t_z, -t_y
            rx_deg = math.degrees(math.atan2(-t_y, t_z))
            h_off = surf_y + 0.015  # +0.015..0.034 cm proud above stitch shelf
            x_inset = 0.5 * w - 0.16

            for xs, slbl in ((-1.0, "L"), (1.0, "R")):
                instance_template(
                    stitch_tmpl,
                    f"Stitch_{arm_lbl}_{slbl}_{ki:02d}_INST",
                    stitches_grp,
                    pos=(xs * x_inset, y_c + h_off * ny, z_c + h_off * nz),
                    rot=(rx_deg, xs * 6.0, 0.0),
                )

    # 3. Overlapping Leather Strap Tail + 2 Keeper Loops (width=0.55 cm) + 5 Recessed Oval Sizing Holes
    # Tail rides neatly outside lower +Z (6 o'clock) curve from clasp edge up into the brightly lit upper flank
    tail_s0 = arm_len * 0.94
    tail_s1 = arm_len * 0.36
    tail_len = tail_s0 - tail_s1  # ~4.1 cm overlapping leather tail tongue
    n_u = 84
    n_x = 18
    tail_verts: list[tuple[float, float, float]] = []
    tail_faces: list[list[int]] = []

    # 5 evenly spaced oval hole stations along upper exposed portion of tail (clear of keepers at 0.12, 0.31)
    hole_u = [0.46 + 0.11 * hi for hi in range(5)]

    # Build top + bottom closed tail grid so 5 oval sizing pin-holes punch genuine 3D recessed depressions
    top_grid: list[list[int]] = []
    bot_grid: list[list[int]] = []
    for iu in range(n_u + 1):
        u = iu / float(n_u)
        s_val = tail_s0 - u * tail_len
        t_arm = min(1.0, s_val / arm_len)
        z_c, y_c, tz, ty = _eval_arm_at_s(s_arr, pts, s_val)
        ny, nz = tz, -ty
        # Main arm outer top sits around 0.5*thk + 0.045; tail rides snugly atop it (zero gap/clipping)
        thk_main = 0.38 * (1.0 - t_arm) + 0.26 * t_arm
        rad_base = 0.5 * thk_main + 0.145
        w_tail = (1.76 * (1.0 - 0.08 * u)) * (1.0 - 0.25 * max(0.0, (u - 0.88) / 0.12) ** 2)
        hw = 0.5 * w_tail
        t_tail = 0.22

        row_top: list[int] = []
        row_bot: list[int] = []
        for ix in range(n_x + 1):
            vx_n = -1.0 + 2.0 * (ix / float(n_x))
            xx = vx_n * hw
            # Domed top crown
            arch = 0.028 * max(0.0, 1.0 - (abs(vx_n) / 0.85) ** 2)

            # Check distance to 5 oval pin holes (rx=0.058 cm, ru_world=0.095 cm)
            pit = 0.0
            for hu in hole_u:
                ds_h = (u - hu) * tail_len
                ell_r = math.hypot(xx / 0.058, ds_h / 0.095)
                if ell_r < 1.05:
                    wall_t = max(0.0, min(1.0, (1.05 - ell_r) / 0.28))
                    pit = max(pit, 0.180 * wall_t)

            ly_top = rad_base + 0.5 * t_tail + arch - pit
            ly_bot = rad_base - 0.5 * t_tail

            row_top.append(len(tail_verts))
            tail_verts.append((xx, y_c + ly_top * ny, z_c + ly_top * nz))
            row_bot.append(len(tail_verts))
            tail_verts.append((xx, y_c + ly_bot * ny, z_c + ly_bot * nz))

        top_grid.append(row_top)
        bot_grid.append(row_bot)

    for iu in range(n_u):
        for ix in range(n_x):
            tail_faces.append([top_grid[iu][ix], top_grid[iu + 1][ix], top_grid[iu + 1][ix + 1], top_grid[iu][ix + 1]])
            tail_faces.append([bot_grid[iu][ix], bot_grid[iu][ix + 1], bot_grid[iu + 1][ix + 1], bot_grid[iu + 1][ix]])
    # Perimeter walls (start cap, end cap, left edge, right edge)
    for ix in range(n_x):
        tail_faces.append([bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]])
        tail_faces.append([top_grid[n_u][ix], top_grid[n_u][ix + 1], bot_grid[n_u][ix + 1], bot_grid[n_u][ix]])
    for iu in range(n_u):
        tail_faces.append([bot_grid[iu + 1][0], bot_grid[iu][0], top_grid[iu][0], top_grid[iu + 1][0]])
        tail_faces.append([bot_grid[iu][n_x], bot_grid[iu + 1][n_x], top_grid[iu + 1][n_x], top_grid[iu][n_x]])

    create_mesh_openmaya("Strap_OverlapTail_M_Leather_GEO", tail_verts, tail_faces, parent=strap_grp, soft_angle=35.0)

    # Tail contrast perimeter stitches (along 4.1 cm tail @ 0.22 cm pitch)
    n_tail_st = int((tail_len - 0.28) / 0.22)
    for ki in range(n_tail_st):
        u = min(0.94, 0.04 + (ki * 0.22) / tail_len)
        s_val = tail_s0 - u * tail_len
        t_arm = min(1.0, s_val / arm_len)
        z_c, y_c, tz, ty = _eval_arm_at_s(s_arr, pts, s_val)
        ny, nz = tz, -ty
        rx_deg = math.degrees(math.atan2(-ty, tz))
        thk_main = 0.38 * (1.0 - t_arm) + 0.26 * t_arm
        h_off = (0.5 * thk_main + 0.145) + 0.115
        w_tail = (1.76 * (1.0 - 0.08 * u)) * (1.0 - 0.25 * max(0.0, (u - 0.88) / 0.12) ** 2)
        for xs, slbl in ((-1.0, "L"), (1.0, "R")):
            instance_template(
                stitch_tmpl,
                f"Stitch_Tail_{slbl}_{ki:02d}_INST",
                stitches_grp,
                pos=(xs * (0.5 * w_tail - 0.15), y_c + h_off * ny, z_c + h_off * nz),
                rot=(rx_deg, xs * 6.0, 0.0),
            )

    # Twin Snug Leather Keeper Loops (width = 0.55 cm along curve) clustered cleanly near clasp (0.12, 0.31)
    for ki, u_keep in enumerate((0.12, 0.31)):
        s_k = tail_s0 - u_keep * tail_len
        z_c, y_c, tz, ty = _eval_arm_at_s(s_arr, pts, s_k)
        rx_deg = math.degrees(math.atan2(-ty, tz))
        k_grp = ensure_group(f"Strap_Keeper_{ki:02d}_GRP", strap_grp)
        set_srt(k_grp, pos=(0.0, y_c, z_c), rot=(rx_deg, 0.0, 0.0))

        t_arm = min(1.0, s_k / arm_len)
        w_band = 2.18 * (1.0 - t_arm) + 1.80 * t_arm
        thk_band = 0.38 * (1.0 - t_arm) + 0.26 * t_arm
        hw_k = 0.5 * w_band + 0.065
        y_in = -(0.5 * thk_band + 0.015)
        y_out = (0.5 * thk_band + 0.145) + 0.12 + 0.035
        w_full = 2.0 * hw_k
        h_full = y_out - y_in
        y_mid = 0.5 * (y_out + y_in)
        poly_box(f"Keeper_{ki:02d}_Top_M_Leather_GEO", (0.0, y_out + 0.035, 0.0), (w_full + 0.04, 0.085, 0.55), parent=k_grp, bevel=0.016, segments=2)
        poly_box(f"Keeper_{ki:02d}_Bot_M_Leather_GEO", (0.0, y_in - 0.035, 0.0), (w_full + 0.04, 0.085, 0.55), parent=k_grp, bevel=0.016, segments=2)
        for xs, slbl in ((-1.0, "L"), (1.0, "R")):
            poly_box(
                f"Keeper_{ki:02d}_Side_{slbl}_M_Leather_GEO",
                (xs * (hw_k + 0.01), y_mid, 0.0),
                (0.085, h_full + 0.06, 0.55),
                parent=k_grp,
                bevel=0.016,
                segments=2,
            )

    # 4. Machined Folding Deployment Clasp at Bottom Loop (3.2 x 2.0 x 0.44 cm, Y ~ -5.60, Z = 0.0)
    clasp_half_l = 1.60
    n_arc = 36
    cov_rings: list[list[tuple[float, float, float]]] = []
    for iz in range(n_arc + 1):
        z = -clasp_half_l + (2.0 * clasp_half_l) * (iz / float(n_arc))
        yc = -5.60 + 0.067 * (z * z)
        y_bot = min(-5.64, yc - 0.22)
        y_top = yc + 0.20
        cov_rings.append([
            (-0.82, y_bot, z),
            (-0.84, y_bot + 0.02, z),
            (-0.84, y_top - 0.02, z),
            (-0.81, y_top, z),
            (0.0, y_top + 0.035, z),
            (0.81, y_top, z),
            (0.84, y_top - 0.02, z),
            (0.84, y_bot + 0.02, z),
            (0.82, y_bot, z),
        ])
    create_loft_rings("Clasp_OuterCover_M_SteelBrushed_GEO", cov_rings, parent=clasp_grp, cap_start=True, cap_end=True, bevel=0.0, segments=2, soft_angle=45.0)

    for xs, slbl in ((-1.0, "L"), (1.0, "R")):
        rail_rings: list[list[tuple[float, float, float]]] = []
        xa = xs * 0.86
        xb = xs * 0.98
        xc = xs * 1.00
        for iz in range(n_arc + 1):
            z = -clasp_half_l + (2.0 * clasp_half_l) * (iz / float(n_arc))
            yc = -5.60 + 0.067 * (z * z)
            y_bot = min(-5.64, yc - 0.22)
            y_top = yc + 0.20
            pts_r = [
                (xa, y_bot + 0.015, z),
                (xa, y_top - 0.015, z),
                (xa + xs * 0.02, y_top, z),
                (xb, y_top - 0.015, z),
                (xc, y_top - 0.035, z),
                (xc, y_bot + 0.035, z),
                (xb, y_bot + 0.015, z),
                (xa + xs * 0.02, y_bot, z),
            ]
            if xs < 0.0:
                pts_r.reverse()
            rail_rings.append(pts_r)
        create_loft_rings(f"Clasp_SideRail_{slbl}_M_SteelPolished_GEO", rail_rings, parent=clasp_grp, cap_start=True, cap_end=True, bevel=0.0, segments=2, soft_angle=45.0)

        poly_box(f"Clasp_PushButtonBezel_{slbl}_M_SteelPolished_GEO", (xs * 0.98, -5.58, 0.0), (0.08, 0.24, 0.56), parent=clasp_grp, bevel=0.012, segments=2)
        poly_box(f"Clasp_PushButton_{slbl}_M_SteelBrushed_GEO", (xs * 1.06, -5.58, 0.0), (0.14, 0.18, 0.44), parent=clasp_grp, bevel=0.014, segments=2)

    # Overlapping inner folding deployment swing-arm blades tucked cleanly inside clasp
    poly_box("Clasp_InnerBaseBlade_M_SteelBrushed_GEO", (0.0, -5.30, 0.0), (1.56, 0.070, 2.80), parent=clasp_grp, bevel=0.012, segments=2)
    poly_box("Clasp_SwingBlade_A_M_SteelPolished_GEO", (-0.36, -5.22, 0.30), (0.68, 0.060, 2.05), parent=clasp_grp, rot=(-3.0, 0.0, 0.0), bevel=0.012, segments=2)
    poly_box("Clasp_SwingBlade_B_M_SteelPolished_GEO", (0.36, -5.22, -0.30), (0.68, 0.060, 2.05), parent=clasp_grp, rot=(3.0, 0.0, 0.0), bevel=0.012, segments=2)
    poly_cyl("Clasp_CenterHingePin_M_SteelPolished_GEO", (0.0, -5.24, 0.0), 0.052, 1.70, parent=clasp_grp, sx=16, rot=(0.0, 0.0, 90.0), bevel=0.008, segments=2)

    log("[Chrono-Strap] Built Padded Stitched Leather Strap, 2 Keeper Loops, 5 Oval Pin-Holes, Contrast Stitches & Deployment Clasp.")
    return strap_grp, clasp_grp


# ===========================================================================
# 3. PART C: EXHIBITION SAPPHIRE CASEBACK & SKELETON ROTOR (Caseback_GRP)
# ===========================================================================


def build_exhibition_caseback(watch_grp: str) -> str:
    """Replace placeholder caseback with 6-notch threaded ring, 6 screws, rear sapphire & skeleton rotor."""
    for old_cb in ("Case_BackRing_M_SteelBrushed_GEO", "Case_BackCrystal_M_Sapphire_GEO"):
        if cmds.objExists(old_cb):
            cmds.delete(old_cb)
    for old_sc in cmds.ls("CasebackScrew_*_INST") or []:
        if cmds.objExists(old_sc):
            cmds.delete(old_sc)

    cb_grp = ensure_group("Caseback_GRP", watch_grp)

    n_theta = 216
    r_in = 1.62
    r_out = 2.02
    notch_r = 0.115
    notch_depth = 0.090

    cb_verts: list[tuple[float, float, float]] = []
    cb_faces: list[list[int]] = []
    cb_rings: list[list[int]] = []
    for si in range(n_theta):
        ang = 2.0 * math.pi * si / n_theta
        ca, sa = math.cos(ang), math.sin(ang)
        mod60 = (ang * 180.0 / math.pi) % 60.0
        d_deg = min(mod60, 60.0 - mod60)
        s_arc = r_out * math.radians(d_deg)
        cut = notch_depth * math.sqrt(max(0.0, 1.0 - (s_arc / notch_r) ** 2)) if s_arc < notch_r else 0.0
        ro = r_out - cut

        prof = (
            (r_in, 0.025),
            (r_in + 0.04, 0.000),
            (ro - 0.04, 0.000),
            (ro, 0.030),
            (ro, 0.140),
            (r_in + 0.02, 0.140),
            (r_in + 0.02, 0.105),
            (r_in, 0.105),
        )
        row: list[int] = []
        for rr, yy in prof:
            cb_verts.append((rr * ca, yy, rr * sa))
            row.append(len(cb_verts) - 1)
        cb_rings.append(row)

    for si in range(n_theta):
        r0 = cb_rings[si]
        r1 = cb_rings[(si + 1) % n_theta]
        for p in range(8):
            pn = (p + 1) % 8
            cb_faces.append([r0[p], r0[pn], r1[pn], r1[p]])

    create_mesh_openmaya("Caseback_NotchedRing_M_SteelBrushed_GEO", cb_verts, cb_faces, parent=cb_grp, soft_angle=35.0)
    inner_trim = ((1.62, -0.004), (1.70, -0.004), (1.71, 0.015), (1.62, 0.015))
    create_revolved_profile("Caseback_InnerBezel_M_SteelPolished_GEO", inner_trim, radial_segs=72, parent=cb_grp, soft_angle=45.0)

    for ki in range(6):
        ang = math.radians(ki * 60.0 + 30.0)
        poly_cyl(
            f"Caseback_Screw_{ki:02d}_M_SteelPolished_GEO",
            (1.83 * math.cos(ang), 0.006, 1.83 * math.sin(ang)),
            0.052,
            0.020,
            parent=cb_grp,
            sx=18,
            bevel=0.005,
            segments=2,
        )

    poly_cyl("Caseback_RearCrystal_M_Sapphire_GEO", (0.0, 0.080, 0.0), 1.64, 0.040, parent=cb_grp, sx=72, bevel=0.006, segments=2)

    rotor_grp = ensure_group("AutomaticRotor_GRP", cb_grp)
    hub_prof = ((0.075, 0.116), (0.240, 0.116), (0.255, 0.135), (0.255, 0.180), (0.210, 0.188), (0.075, 0.188))
    create_revolved_profile("Rotor_BearingHub_M_SteelPolished_GEO", hub_prof, radial_segs=36, parent=rotor_grp, soft_angle=40.0)
    for bi in range(7):
        bang = math.radians(bi * (360.0 / 7.0))
        poly_sphere(
            f"Rotor_BearingBall_{bi:02d}_M_SteelPolished_GEO",
            (0.160 * math.cos(bang), 0.118, 0.160 * math.sin(bang)),
            0.022,
            parent=rotor_grp,
            sx=12,
            sy=10,
        )

    ang_start, ang_end, n_seg_r = -15.0, 175.0, 42
    collar_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        collar_pts.append((0.38 * math.cos(a), 0.38 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        collar_pts.append((0.23 * math.cos(a), 0.23 * math.sin(a)))
    create_prism_y("Rotor_InnerCollar_M_SteelBrushed_GEO", collar_pts, 0.136, 0.168, parent=rotor_grp, bevel=0.008, segments=2)

    for si, sang_deg in enumerate((-10.0, 50.0, 110.0, 170.0)):
        sar = math.radians(sang_deg)
        poly_box(
            f"Rotor_Spoke_{si:02d}_M_SteelBrushed_GEO",
            (0.85 * math.cos(sar), 0.152, 0.85 * math.sin(sar)),
            (1.06, 0.032, 0.095),
            parent=rotor_grp,
            rot=(0.0, -sang_deg, 0.0),
            bevel=0.008,
            segments=2,
        )

    rib_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + 5.0 + (ang_end - ang_start - 10.0) * (k / float(n_seg_r)))
        rib_pts.append((0.95 * math.cos(a), 0.95 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + 5.0 + (ang_end - ang_start - 10.0) * (k / float(n_seg_r)))
        rib_pts.append((0.86 * math.cos(a), 0.86 * math.sin(a)))
    create_prism_y("Rotor_MidRib_M_SteelBrushed_GEO", rib_pts, 0.138, 0.164, parent=rotor_grp, bevel=0.006, segments=2)

    mass_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        mass_pts.append((1.56 * math.cos(a), 1.56 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        mass_pts.append((1.31 * math.cos(a), 1.31 * math.sin(a)))
    create_prism_y("Rotor_GoldMassRim_M_Brass_GEO", mass_pts, 0.125, 0.175, parent=rotor_grp, bevel=0.012, segments=2)

    log("[Chrono-Caseback] Built 6-Notch Caseback Ring, 6 Screws, Rear Sapphire & Gold/Steel Rotor.")
    return cb_grp


# ===========================================================================
# 4. LEATHER & STITCH SHADERS + GROUNDING & 360-DEGREE CAMERAS
# ===========================================================================


def _build_leather_and_stitch_shaders() -> dict[str, str]:
    """Create UV-free procedural Mat_Leather_Strap & Mat_Stitch_Thread Arnold PBR shading groups."""
    for n in (
        "SG_Leather_Strap",
        "Mat_Leather_Strap",
        "LeatherStrap_Noise",
        "LeatherStrap_Rough",
        "LeatherStrap_AO",
        "LeatherStrap_AOMult",
        "LeatherStrap_Bump",
        "SG_Stitch_Thread",
        "Mat_Stitch_Thread",
    ):
        if cmds.objExists(n):
            cmds.delete(n)

    # 1. Mat_Leather_Strap: deep espresso calfskin (0.045, 0.032, 0.026), rough 0.42..0.58, grain scale=35.0, bumpHeight=0.015
    m_lt = cmds.shadingNode("aiStandardSurface", asShader=True, name="Mat_Leather_Strap")
    sg_lt = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="SG_Leather_Strap")
    cmds.connectAttr(f"{m_lt}.outColor", f"{sg_lt}.surfaceShader", force=True)

    n_lt = cmds.shadingNode("aiNoise", asTexture=True, name="LeatherStrap_Noise")
    safe_set_attr(n_lt, "coordSpace", 0)
    safe_set_attr(n_lt, "scale", 35.0, 35.0, 35.0, type="double3")
    safe_set_attr(n_lt, "octaves", 5)
    safe_set_attr(n_lt, "distortion", 0.45)
    safe_set_attr(n_lt, "color1", 0.036, 0.025, 0.020, type="double3")
    safe_set_attr(n_lt, "color2", 0.054, 0.039, 0.032, type="double3")

    ao_lt = cmds.shadingNode("aiAmbientOcclusion", asShader=True, name="LeatherStrap_AO")
    safe_set_attr(ao_lt, "samples", 4)
    safe_set_attr(ao_lt, "spread", 0.85)
    safe_set_attr(ao_lt, "farClip", 0.45)
    safe_set_attr(ao_lt, "white", 1.0, 1.0, 1.0, type="double3")
    safe_set_attr(ao_lt, "black", 0.25, 0.22, 0.20, type="double3")

    mult_lt = cmds.shadingNode("aiMultiply", asUtility=True, name="LeatherStrap_AOMult")
    cmds.connectAttr(f"{n_lt}.outColor", f"{mult_lt}.input1", force=True)
    cmds.connectAttr(f"{ao_lt}.outColor", f"{mult_lt}.input2", force=True)
    cmds.connectAttr(f"{mult_lt}.outColor", f"{m_lt}.baseColor", force=True)

    rv_lt = cmds.shadingNode("remapValue", asUtility=True, name="LeatherStrap_Rough")
    safe_set_attr(rv_lt, "inputMin", 0.0)
    safe_set_attr(rv_lt, "inputMax", 1.0)
    safe_set_attr(rv_lt, "outputMin", 0.42)
    safe_set_attr(rv_lt, "outputMax", 0.58)
    cmds.connectAttr(f"{n_lt}.outColorR", f"{rv_lt}.inputValue", force=True)
    cmds.connectAttr(f"{rv_lt}.outValue", f"{m_lt}.specularRoughness", force=True)

    bmp_lt = cmds.shadingNode("aiBump2d", asUtility=True, name="LeatherStrap_Bump")
    safe_set_attr(bmp_lt, "bumpHeight", 0.015)
    cmds.connectAttr(f"{n_lt}.outColorR", f"{bmp_lt}.bumpMap", force=True)
    cmds.connectAttr(f"{bmp_lt}.outValue", f"{m_lt}.normalCamera", force=True)

    safe_set_attr(m_lt, "base", 1.0)
    safe_set_attr(m_lt, "metalness", 0.0)
    safe_set_attr(m_lt, "specular", 0.45)

    # 2. Mat_Stitch_Thread: warm cream waxed linen (0.78, 0.72, 0.60), rough=0.72, sheen=0.35
    m_st = cmds.shadingNode("aiStandardSurface", asShader=True, name="Mat_Stitch_Thread")
    sg_st = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="SG_Stitch_Thread")
    cmds.connectAttr(f"{m_st}.outColor", f"{sg_st}.surfaceShader", force=True)

    safe_set_attr(m_st, "base", 1.0)
    safe_set_attr(m_st, "baseColor", 0.78, 0.72, 0.60, type="double3")
    safe_set_attr(m_st, "metalness", 0.0)
    safe_set_attr(m_st, "specular", 0.25)
    safe_set_attr(m_st, "specularRoughness", 0.72)
    safe_set_attr(m_st, "sheen", 0.35)
    safe_set_attr(m_st, "sheenRoughness", 0.55)
    safe_set_attr(m_st, "sheenColor", 0.85, 0.80, 0.70, type="double3")

    return {"Leather": sg_lt, "Stitch": sg_st}


def assign_all_shaders(root: str = SCENE_ROOT) -> dict[str, int]:
    """Assign existing + Leather/Stitch PBR shading groups across all visible mesh instances."""
    extra = _build_leather_and_stitch_shaders()
    lib = {
        "SteelBrushed": "SG_Steel_Brushed",
        "SteelPolished": "SG_Steel_Polished",
        "Brass": "SG_Brass_Gears",
        "BluedSteel": "SG_Blued_Steel",
        "Ruby": "SG_Ruby_Jewel",
        "Sapphire": "SG_Sapphire_Glass",
        "DarkMainplate": "SG_Dark_Mainplate",
        "Slate": "SG_Slate_Plinth",
        "Leather": extra["Leather"],
        "Stitch": extra["Stitch"],
    }
    all_meshes = cmds.ls(type="mesh", allPaths=True, long=True) or []
    root_tag = f"|{root}|"
    buckets: dict[str, list[str]] = {}
    count = 0
    for mpath in all_meshes:
        if not (mpath.startswith(root_tag) or root_tag in mpath):
            continue
        if cmds.getAttr(f"{mpath}.intermediateObject"):
            continue
        xform = mpath.split("|")[-2]
        tag = xform.split("_M_")[-1].split("_")[0] if "_M_" in xform else "SteelBrushed"
        sg = lib.get(tag, lib["SteelBrushed"])
        buckets.setdefault(sg, []).append(mpath)
        count += 1
        if tag in ("Sapphire", "Ruby"):
            safe_set_attr(mpath, "aiOpaque", 0)

    for sg, paths in buckets.items():
        if cmds.objExists(sg):
            cmds.sets(paths, edit=True, forceElement=sg)

    log(f"[Chrono-Shaders] Assigned Arnold PBR shaders across {count} mesh paths (incl. Mat_Leather_Strap & Mat_Stitch_Thread).")
    return {sg: len(p) for sg, p in buckets.items()}


def ground_watch_on_base(geo_grp: str, watch_grp: str) -> float:
    """Reposition dark slate plinth beneath Y=0.0 and ground closed leather strap clasp loop flush on Y=0.0."""
    for old_p in (
        "Plinth_FrontCradlePad_M_Slate_GEO",
        "Plinth_FrontCradleStop_M_Slate_GEO",
        "Plinth_BackSupport_L_M_Slate_GEO",
        "Plinth_BackSupport_R_M_Slate_GEO",
        "Plinth_FrontGrooveBar_M_Slate_GEO",
    ):
        if cmds.objExists(old_p):
            cmds.delete(old_p)

    set_srt(watch_grp, pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0))
    wbb = cmds.exactWorldBoundingBox(watch_grp)
    y_lift = -wbb[1]
    set_srt(watch_grp, pos=(0.0, y_lift, 0.0), rot=(0.0, 0.0, 0.0))

    if cmds.objExists("Plinth_BaseBlock_M_Slate_GEO"):
        pbb = cmds.exactWorldBoundingBox("Plinth_BaseBlock_M_Slate_GEO")
        cy = cmds.getAttr("Plinth_BaseBlock_M_Slate_GEO.translateY")
        cmds.setAttr("Plinth_BaseBlock_M_Slate_GEO.translateY", cy - pbb[4])
        cmds.setAttr("Plinth_BaseBlock_M_Slate_GEO.scale", 1.4, 1.0, 1.4, type="double3")
    else:
        plinth_grp = ensure_group("Plinth_GRP", geo_grp)
        poly_box("Plinth_BaseBlock_M_Slate_GEO", (0.0, -0.60, 0.0), (14.0, 1.20, 14.0), parent=plinth_grp, bevel=0.065, segments=2)

    wbb_after = cmds.exactWorldBoundingBox(watch_grp)
    log(f"[Chrono-Grounding] Grounded Watch_Assembly_GRP flush on Y={wbb_after[1]:.4f} cm (top Y={wbb_after[4]:.3f} cm).")
    return y_lift


def update_lighting_and_cameras(root: str = SCENE_ROOT, y_lift: float = 5.82) -> None:
    dial_bb = cmds.exactWorldBoundingBox("Hands_CenterCap_M_SteelPolished_GEO")
    dial_ctr = (
        0.5 * (dial_bb[0] + dial_bb[3]),
        0.5 * (dial_bb[1] + dial_bb[4]),
        0.5 * (dial_bb[2] + dial_bb[5]),
    )
    tourb_bb = cmds.exactWorldBoundingBox("Tourbillon_CageCenterCap_M_SteelBrushed_GEO")
    tourb_ctr = (
        0.5 * (tourb_bb[0] + tourb_bb[3]),
        0.5 * (tourb_bb[1] + tourb_bb[4]),
        0.5 * (tourb_bb[2] + tourb_bb[5]),
    )

    if cmds.objExists("SkyDome_StudioShape"):
        safe_set_attr("SkyDome_StudioShape", "intensity", 0.85)
    light_updates = (
        ("Key_Softbox_Warm", (-14.5, 7.5, 14.0), (0.0, 4.0, 0.0), (22.0, 24.0, 1.0), 1.25, 0.54),
        ("Rim_Strip_Cool", (19.0, 5.0, -6.5), (0.0, 4.2, 0.0), (16.0, 26.0, 1.0), 1.05, 0.54),
        ("Fill_Top_Card", (3.0, 23.0, 3.0), dial_ctr, (38.0, 32.0, 1.0), -0.25, 0.45),
    )
    for lname, pos, tgt, scl, exp, spec_m in light_updates:
        if cmds.objExists(lname):
            set_srt(lname, pos=pos, rot=aim_rotation(pos, tgt), scale=scl)
            lshps = cmds.listRelatives(lname, shapes=True, fullPath=True) or []
            if lshps:
                safe_set_attr(lshps[0], "aiExposure", exp)
                safe_set_attr(lshps[0], "exposure", exp)
                safe_set_attr(lshps[0], "aiSpecular", spec_m)

    cam_specs = (
        ("Cam_Hero_3Q", (20.5, 27.5, 24.0), (0.0, 3.65, 0.0), 85.0, False),
        ("Cam_Side_Crown", (40.5, 5.6, 5.5), (0.0, 3.40, 0.0), 85.0, False),
        ("Cam_Caseback_3Q", (13.5, 0.75, -5.2), (0.0, 5.55, 0.0), 62.0, False),
        ("Cam_Top_Dial", (0.0, y_lift + 27.0, 0.25), dial_ctr, 85.0, False),
        ("Cam_Macro_Tourbillon", (1.45, y_lift + 3.20, 2.30), tourb_ctr, 90.0, True),
    )
    cams_grp = f"{root}|CAMERAS_GRP"
    for cname, pos, tgt, focal, dof in cam_specs:
        if not cmds.objExists(cname):
            cam_x, _ = cmds.camera(
                focalLength=focal,
                nearClipPlane=0.05,
                farClipPlane=500.0,
                horizontalFilmAperture=1.417,
                verticalFilmAperture=0.797,
            )
            cam_x = safe_parent(cam_x, cams_grp)
            cam_x = cmds.rename(cam_x, cname)
            cam_s = cmds.listRelatives(cam_x, shapes=True, fullPath=True)[0]
            cmds.rename(cam_s, f"{cname}Shape")
        cam_s = cmds.listRelatives(cname, shapes=True, fullPath=True)[0]
        safe_set_attr(cam_s, "focalLength", focal)
        safe_set_attr(cam_s, "nearClipPlane", 0.05)
        safe_set_attr(cam_s, "farClipPlane", 500.0)
        safe_set_attr(cam_s, "renderable", 1)
        set_srt(cname, pos=pos, rot=aim_rotation(pos, tgt))
        if dof:
            fdist = math.dist(pos, tourb_ctr)
            safe_set_attr(cam_s, "aiEnableDOF", 1)
            safe_set_attr(cam_s, "aiApertureSize", 0.04)
            safe_set_attr(cam_s, "aiFocusDistance", fdist)
            safe_set_attr(cam_s, "focusDistance", fdist)

    log("[Chrono-Cameras] Framed Key/Rim/Fill softboxes and 5 360-degree macro cameras.")


# ===========================================================================
# 5. AUDIT & VERIFICATION RENDERING
# ===========================================================================


def audit_chrono_watch(root: str = SCENE_ROOT) -> dict[str, object]:
    errors: list[str] = []

    allowed = {"persp", "top", "front", "side", root}
    orphans = [t for t in (cmds.ls(assemblies=True) or []) if t not in allowed]
    if orphans:
        errors.append(f"Orphaned world assemblies: {orphans}")

    for g in ("Pushers_GRP", "Strap_GRP", "Clasp_GRP", "Caseback_GRP"):
        gp = f"{root}|GEO_GRP|Watch_Assembly_GRP|{g}"
        if not cmds.objExists(gp):
            errors.append(f"Missing required chronograph completion group: {gp}")

    for shd in ("Mat_Leather_Strap", "Mat_Stitch_Thread"):
        if not cmds.objExists(shd):
            errors.append(f"Missing required shader: {shd}")

    all_meshes = cmds.ls(root, dag=True, allPaths=True, type="mesh", noIntermediate=True, long=True) or []
    visible_meshes = [m for m in all_meshes if "|TEMPLATES_GRP|" not in m]
    init_members = set(cmds.sets("initialShadingGroup", query=True) or [])
    on_lambert1 = [m for m in all_meshes if (m in init_members or m.split("|")[-1] in init_members)]
    if on_lambert1:
        errors.append(f"{len(on_lambert1)} meshes on lambert1: {on_lambert1[:4]}")

    front_crys = [m for m in visible_meshes if "Crystal_SapphireDome" in m]
    rear_crys = [m for m in visible_meshes if "Caseback_RearCrystal" in m]
    ruby_shapes = [m for m in visible_meshes if "_M_Ruby_" in m]
    for grp_lbl, shapes in (("FrontCrystal", front_crys), ("RearCrystal", rear_crys), ("Ruby", ruby_shapes)):
        if not shapes:
            errors.append(f"Missing transparent mesh group: {grp_lbl}")
        for shp in shapes:
            if cmds.getAttr(f"{shp}.aiOpaque") != 0:
                errors.append(f"{grp_lbl} {shp} does not have aiOpaque=0")

    wbb = cmds.exactWorldBoundingBox(f"{root}|GEO_GRP|Watch_Assembly_GRP")
    if abs(wbb[1]) > 0.02:
        errors.append(f"Watch_Assembly_GRP minY={wbb[1]:.4f} not grounded at Y=0.0")

    stitch_count = len(cmds.ls("Stitch_*_INST", type="transform") or [])
    if stitch_count < 80:
        errors.append(f"Too few perimeter stitch instances: {stitch_count}")

    report = {
        "errors": errors,
        "visible_meshes": len(visible_meshes),
        "total_mesh_paths": len(all_meshes),
        "stitch_instances": stitch_count,
        "on_lambert1": len(on_lambert1),
        "front_rear_opaque0": (
            [cmds.getAttr(f"{m}.aiOpaque") for m in front_crys],
            [cmds.getAttr(f"{m}.aiOpaque") for m in rear_crys],
        ),
        "watch_bounds_cm": tuple(round(v, 3) for v in wbb),
    }

    print("=== TOURBILLON CHRONOGRAPH COMPLETION AUDIT ===", flush=True)
    print(f"  Visible Meshes             : {report['visible_meshes']} (total paths: {report['total_mesh_paths']})", flush=True)
    print(f"  Contrast Stitch Instances  : {report['stitch_instances']}", flush=True)
    print(f"  Meshes on lambert1         : {report['on_lambert1']}", flush=True)
    print(f"  Front / Rear Sapphire Opaq : {report['front_rear_opaque0'][0]} / {report['front_rear_opaque0'][1]}", flush=True)
    print(f"  Watch Bounds (cm)          : {report['watch_bounds_cm']}", flush=True)
    print(f"  Audit Errors ({len(errors)})          : {errors if errors else 'NONE - ALL CHECKS PASSED'}", flush=True)
    return report


def render_verification_views(
    output_dir: str = RENDER_DIR,
    width: int = 960,
    height: int = 540,
    aa_samples: int = 2,
    include_wireframe: bool = False,
) -> dict[str, str]:
    os.makedirs(output_dir, exist_ok=True)
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")

    prev_aa = cmds.getAttr("defaultArnoldRenderOptions.AASamples")
    prev_pref = cmds.getAttr("defaultRenderGlobals.imageFilePrefix") or ""
    safe_set_attr("defaultArnoldRenderOptions", "AASamples", aa_samples)

    wf_aov = dict(__import__("mtoa.aovs").aovs.AOVInterface().getAOVNodes(names=True)).get("wireframe")
    if wf_aov:
        safe_set_attr(wf_aov, "enabled", 1 if include_wireframe else 0)

    cams = (
        ("Cam_Hero_3Q", "chrono_hero_3q"),
        ("Cam_Side_Crown", "chrono_side_crown"),
        ("Cam_Caseback_3Q", "chrono_caseback_3q"),
        ("Cam_Top_Dial", "chrono_top_dial"),
        ("Cam_Macro_Tourbillon", "chrono_macro_tourbillon"),
    )
    all_cams = [c for c, _ in cams if cmds.objExists(c)]
    outs: dict[str, str] = {}
    for cname, tag in cams:
        if not cmds.objExists(cname):
            continue
        for cn in all_cams:
            safe_set_attr(f"{cn}Shape", "renderable", 1 if cn == cname else 0)
        prefix = os.path.join(output_dir, f"{tag}_<RenderPass>").replace("\\", "/")
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", prefix, type="string")
        cmds.arnoldRender(w=width, h=height, cam=cname)
        passes = ("beauty", "wireframe") if include_wireframe else ("beauty",)
        for rp in passes:
            p = os.path.join(output_dir, f"{tag}_{rp}.png")
            if os.path.exists(p):
                outs[f"{tag}_{rp}"] = p
                log(f"[Render] {cname} ({rp}) -> {p}")

    for cn in all_cams:
        safe_set_attr(f"{cn}Shape", "renderable", 1)
    if wf_aov:
        safe_set_attr(wf_aov, "enabled", 1)
    safe_set_attr("defaultArnoldRenderOptions", "AASamples", prev_aa)
    cmds.setAttr("defaultRenderGlobals.imageFilePrefix", prev_pref, type="string")
    return outs


def run_completion(
    src_scene: str = SRC_SCENE,
    dst_scene: str = DST_SCENE,
    verify_dir: str | None = None,
    verify_w: int = 960,
    verify_h: int = 540,
    verify_aa: int = 2,
    verify_wf: bool = False,
) -> dict[str, object]:
    if not os.path.exists(src_scene):
        raise FileNotFoundError(f"Missing scene: {src_scene}")

    log(f"Opening {src_scene} ...")
    cmds.file(src_scene, open=True, force=True)

    geo_grp = f"{SCENE_ROOT}|GEO_GRP"
    tmpl_grp = f"{geo_grp}|TEMPLATES_GRP"
    watch_grp = f"{geo_grp}|Watch_Assembly_GRP"

    with suspend_refresh():
        build_chrono_pushers(watch_grp)
        build_strap_and_clasp(watch_grp, tmpl_grp)
        build_exhibition_caseback(watch_grp)
        y_lift = ground_watch_on_base(geo_grp, watch_grp)
        assign_all_shaders(SCENE_ROOT)
        if cmds.objExists(f"{SCENE_ROOT}|CAMERAS_GRP"):
            update_lighting_and_cameras(SCENE_ROOT, y_lift=y_lift)

    report = audit_chrono_watch(SCENE_ROOT)

    os.makedirs(os.path.dirname(dst_scene), exist_ok=True)
    cmds.file(rename=dst_scene)
    cmds.file(save=True, type="mayaAscii", force=True)
    log(f"=== SAVED COMPLETE SCENE: {dst_scene} ===")

    if verify_dir:
        render_verification_views(
            output_dir=verify_dir,
            width=verify_w,
            height=verify_h,
            aa_samples=verify_aa,
            include_wireframe=verify_wf,
        )

    return report


if __name__ == "__main__":
    import maya.standalone

    try:
        maya.standalone.initialize(name="python")
    except RuntimeError:
        pass

    vdir = None if os.environ.get("WATCH_CHRONO_SKIP_RENDER") == "1" else os.environ.get("WATCH_CHRONO_DIR", RENDER_DIR)
    vw = int(os.environ.get("WATCH_CHRONO_W", "960"))
    vh = int(os.environ.get("WATCH_CHRONO_H", "540"))
    vaa = int(os.environ.get("WATCH_CHRONO_AA", "2"))
    vwf = os.environ.get("WATCH_CHRONO_WF", "0") == "1"

    rep = run_completion(
        src_scene=SRC_SCENE,
        dst_scene=DST_SCENE,
        verify_dir=vdir,
        verify_w=vw,
        verify_h=vh,
        verify_aa=vaa,
        verify_wf=vwf,
    )
    if rep.get("errors"):
        log(f"WARNING: Audit found {len(rep['errors'])} issue(s)!")
    maya.standalone.uninitialize()
