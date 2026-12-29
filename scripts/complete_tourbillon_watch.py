"""Completion Pass: Full Articulated 3-Link Bracelet, Folding Clasp & Exhibition Caseback
for the Luxury Mechanical Skeleton Tourbillon Watch (Autodesk Maya 2024 + Arnold).

Opens SkeletonWatch_Tourbillon_Lookdev_FINAL.ma (or SkeletonWatch_Tourbillon_ModelAndTex.ma
if needed), adds Bracelet_GRP, Clasp_GRP, and Caseback_GRP under Watch_Assembly_GRP,
grounds the complete hero prop cleanly at Y = 0.0, updates camera/light framing for
360-degree showcase, verifies shading & integrity, and saves SkeletonWatch_Tourbillon_COMPLETE.ma.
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
RENDER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders", "complete")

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
    """Compute XYZ Euler rotation aligning local -Z cleanly to target with Y-up."""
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
    """Extrude a closed 2D (y, z) loop along X from x0 to x1 cleanly."""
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
# 1. PARAMETRIC OYSTER BRACELET CURVE, SELS & 18 3-LINK ASSEMBLIES (Bracelet_GRP)
# ===========================================================================


def _bezier_zy(t: float, p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float]) -> tuple[float, float]:
    mt = 1.0 - t
    z = (mt**3) * p0[0] + 3.0 * (mt**2) * t * p1[0] + 3.0 * mt * (t**2) * p2[0] + (t**3) * p3[0]
    y = (mt**3) * p0[1] + 3.0 * (mt**2) * t * p1[1] + 3.0 * mt * (t**2) * p2[1] + (t**3) * p3[1]
    return (z, y)


def _sample_arm_arclen(
    p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], p3: tuple[float, float], samples: int = 400
) -> tuple[list[float], list[tuple[float, float]]]:
    pts = [_bezier_zy(i / float(samples), p0, p1, p2, p3) for i in range(samples + 1)]
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    return s, pts


def _eval_arm_at_s(s_arr: list[float], pts: list[tuple[float, float]], target_s: float) -> tuple[float, float, float, float]:
    """Return (z, y, tz, ty) at arc-length target_s along arm curve."""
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

    # Finite difference tangent using nearby index
    i0 = max(0, lo - 2)
    i1 = min(len(pts) - 1, hi + 2)
    dz = pts[i1][0] - pts[i0][0]
    dy = pts[i1][1] - pts[i0][1]
    ln = max(1e-8, math.hypot(dz, dy))
    return (z, y, dz / ln, dy / ln)


def _adjust_lugs_for_220_width(watch_grp: str) -> None:
    """Widen lug bay gently to true 2.20 cm (22 mm) while keeping lug roots flush inside r=2.10 cm case."""
    # Push FacetedLug_TMPL inner root ring (.vtx[0..4]) inward to z = -0.28 so widening X to +-1.24 embeds seamlessly
    if cmds.objExists("Lug_Horn_M_SteelPolished_GEO"):
        lug_mesh = "Lug_Horn_M_SteelPolished_GEO"
        n_verts = cmds.polyEvaluate(lug_mesh, vertex=True)
        for vi in range(min(5, n_verts)):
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


def _build_solid_curved_endlink(parent: str, z_sign: float, lbl: str) -> None:
    """Build 3-part Solid End-Link hugging the r=2.10 cm case cylinder flush to spring bar Z=+-2.35 cm."""
    sel_grp = ensure_group(f"EndLink_{lbl}_GRP", parent)

    # 3 segments across width [-1.08 .. +1.08] matching brushed outer + slightly proud polished center Oyster profile
    seg_specs = (
        ("FlankL", -1.08, -0.405, 0.0, "SteelBrushed"),
        ("Center", -0.395, 0.395, 0.016, "SteelPolished"),
        ("FlankR", 0.405, 1.08, 0.0, "SteelBrushed"),
    )
    z_out = 2.50  # SEL exits into Link 0 around Z = +-2.50
    for tag, xa, xb, proud_y, mat_tag in seg_specs:
        nx = 8
        rings: list[list[tuple[float, float, float]]] = []
        for ix in range(nx + 1):
            t = ix / float(nx)
            xx = xa + (xb - xa) * t
            # Inner curve embedded 0.01 cm into r=2.10 cm mid-case wall so zero gap ever shows
            r_in = 2.085
            z_case = math.sqrt(max(0.1, r_in * r_in - xx * xx))
            # Edge crown slight arch for center / lug match
            y_top_case = 0.65 + proud_y - 0.04 * (xx * xx)
            y_bot_case = 0.14
            y_top_out = 0.355 + proud_y - 0.02 * (xx * xx)
            y_bot_out = 0.015
            # 6-point cross-section around curved inner -> beveled outer face
            ring = [
                (xx, y_bot_case, z_sign * z_case),
                (xx, y_top_case, z_sign * z_case),
                (xx, 0.50 + proud_y - 0.03 * (xx * xx), z_sign * (0.55 * z_case + 0.45 * z_out)),
                (xx, y_top_out, z_sign * z_out),
                (xx, y_bot_out, z_sign * z_out),
                (xx, 0.08, z_sign * (0.55 * z_case + 0.45 * z_out)),
            ]
            rings.append(ring)
        create_loft_rings(
            f"EndLink_{lbl}_{tag}_M_{mat_tag}_GEO",
            rings,
            parent=sel_grp,
            cap_start=True,
            cap_end=True,
            bevel=0.014,
            segments=2,
            soft_angle=35.0,
        )


def _oyster_link_yz_profile(half_len: float, half_h: float, center_bulge: float = 0.016) -> list[tuple[float, float]]:
    """Rounded Oyster link cross section in local (Y, Z) where +Y faces away from wrist & +Z is loop tangent."""
    # 10-point arched cross-section: flat wrist-facing bottom (-Y), rounded upper crown (+Y)
    hl = half_len
    hh = half_h
    return [
        (-hh, -hl * 0.88),
        (-hh * 0.45, -hl),
        (hh * 0.55, -hl * 0.94),
        (hh + center_bulge * 0.4, -hl * 0.52),
        (hh + center_bulge, 0.0),
        (hh + center_bulge * 0.4, hl * 0.52),
        (hh * 0.55, hl * 0.94),
        (-hh * 0.45, hl),
        (-hh, hl * 0.88),
        (-hh, 0.0),
    ]


def build_bracelet_and_clasp(watch_grp: str, tmpl_grp: str) -> tuple[str, str]:
    """Build Solid End-Links, 18 Articulated 3-Link Oyster Bracelet Links & Folding Clasp."""
    _adjust_lugs_for_220_width(watch_grp)

    brac_grp = ensure_group("Bracelet_GRP", watch_grp)
    clasp_grp = ensure_group("Clasp_GRP", watch_grp)

    # Link-pin screw head template (radius = 0.06 cm, slotted, on outer link walls)
    lpin_tmpl = ensure_group("LinkPinScrew_TMPL", tmpl_grp)
    cmds.setAttr(f"{lpin_tmpl}.visibility", 0)
    poly_cyl("LinkPin_Base_M_SteelPolished_GEO", (0.0, 0.0, 0.0), 0.060, 0.022, parent=lpin_tmpl, sx=18, rot=(0.0, 0.0, 90.0), bevel=0.005, segments=2)

    # 1. Solid Curved End-Links at 12 o'clock (-Z) and 6 o'clock (+Z)
    _build_solid_curved_endlink(brac_grp, -1.0, "12")
    _build_solid_curved_endlink(brac_grp, 1.0, "06")

    # 2. Parametric Closed Oval Loop Curve (+Z Right Arm spline, mirrored to -Z Left Arm)
    # P0 inside SEL outer face (Z=2.50, Y=0.185); P3 cleanly at clasp entrance (Z=1.64, Y=-5.42)
    # Note C1 slope at P3 = (-5.42 - (-5.00)) / (1.64 - 3.55) = +0.220 matching clasp arc dY/dZ
    p0 = (2.50, 0.185)
    p1 = (4.12, -0.92)
    p2 = (3.55, -5.00)
    p3 = (1.64, -5.42)
    s_arr, pts = _sample_arm_arclen(p0, p1, p2, p3, samples=500)
    arm_len = s_arr[-1]

    # 9 links per arm (18 total links), evenly spaced with exact 0.04 cm articulation gap
    n_per_arm = 9
    pitch = arm_len / float(n_per_arm)
    link_len = pitch - 0.040
    half_len = 0.5 * link_len

    for arm_lbl, z_sign in (("06", 1.0), ("12", -1.0)):
        arm_grp = ensure_group(f"Bracelet_Arm_{arm_lbl}_GRP", brac_grp)
        for li in range(n_per_arm):
            s_center = (li + 0.5) * pitch
            t_taper = (li + 0.5) / float(n_per_arm)
            z_pos, y_pos, tz, ty = _eval_arm_at_s(s_arr, pts, s_center)

            # Width tapers smoothly from 2.16 cm near lug SEL down to 1.80 cm entering clasp
            width = 2.16 * (1.0 - t_taper) + 1.80 * t_taper

            # Clockwise continuous loop tangent & outward normal orientation
            if z_sign > 0.0:
                t_z, t_y = tz, ty
            else:
                z_pos = -z_pos
                # Walking upward on -Z arm (from clasp toward 12 o'clock): dz > 0, dy > 0
                t_z, t_y = tz, -ty
            rx_deg = math.degrees(math.atan2(-t_y, t_z))

            lk_grp = ensure_group(f"Link_{arm_lbl}_{li:02d}_GRP", arm_grp)
            set_srt(lk_grp, pos=(0.0, y_pos, z_pos), rot=(rx_deg, 0.0, 0.0))

            # 3-piece Oyster link cross-section proportions:
            # Outer brushed flanks (0.31*W each, thick 0.34 cm), center proud polished link (0.36*W, thick 0.36 cm)
            w_out = width * 0.31
            w_ctr = width * 0.36
            gap_x = 0.01 * width
            x_edge = 0.5 * width
            x_in = 0.5 * w_ctr + gap_x

            prof_outer = _oyster_link_yz_profile(half_len, 0.170, center_bulge=0.012)
            prof_center = _oyster_link_yz_profile(half_len, 0.180, center_bulge=0.020)

            create_extruded_x(
                f"Link_{arm_lbl}_{li:02d}_OuterL_M_SteelBrushed_GEO",
                prof_outer,
                -x_edge,
                -x_in,
                parent=lk_grp,
                bevel=0.014,
                segments=2,
            )
            create_extruded_x(
                f"Link_{arm_lbl}_{li:02d}_OuterR_M_SteelBrushed_GEO",
                prof_outer,
                x_in,
                x_edge,
                parent=lk_grp,
                bevel=0.014,
                segments=2,
            )
            create_extruded_x(
                f"Link_{arm_lbl}_{li:02d}_Center_M_SteelPolished_GEO",
                prof_center,
                -0.5 * w_ctr,
                0.5 * w_ctr,
                parent=lk_grp,
                bevel=0.014,
                segments=2,
            )

            # Recessed link-pin screw heads (radius = 0.06 cm) on both outer link walls
            for xs, slbl in ((-1.0, "L"), (1.0, "R")):
                instance_template(
                    lpin_tmpl,
                    f"LinkPin_{arm_lbl}_{li:02d}_{slbl}_INST",
                    lk_grp,
                    pos=(xs * (x_edge - 0.002), 0.0, 0.0),
                )

    # 3. Machined Folding Deployment Clasp at Bottom Loop (Y ~ -5.60 cm, Z = 0.0, len=3.4, W=2.0, H=0.48)
    # Centerline arch y_arch(z) = -5.60 + 0.067 * z^2 passes (-5.42 at +-1.64, -5.60 at 0.0)
    clasp_half_l = 1.70
    n_arc = 14
    cov_rings: list[list[tuple[float, float, float]]] = []
    # Outer clasp brushed top cover (width = 1.84 cm between polished side rails, arched along Z)
    for iz in range(n_arc + 1):
        z = -clasp_half_l + (2.0 * clasp_half_l) * (iz / float(n_arc))
        # Flat resting bottom tangent near Z=0 at exact Y = -5.84 cm!
        yc = -5.60 + 0.067 * (z * z)
        y_bot = min(-5.64, yc - 0.24)
        y_top = yc + 0.20
        cov_rings.append([
            (-0.88, y_bot, z),
            (-0.88, y_top, z),
            (0.0, y_top + 0.04, z),
            (0.88, y_top, z),
            (0.88, y_bot, z),
        ])
    create_loft_rings(
        "Clasp_OuterCover_M_SteelBrushed_GEO",
        cov_rings,
        parent=clasp_grp,
        cap_start=True,
        cap_end=True,
        bevel=0.016,
        segments=2,
        soft_angle=35.0,
    )

    # Polished beveled side rails widening clasp to full 2.00 cm (X = +-0.87..+-1.00) + micro-adjust pin holes
    for xs, slbl in ((-1.0, "L"), (1.0, "R")):
        rail_rings: list[list[tuple[float, float, float]]] = []
        x_in_r = min(xs * 0.86, xs * 1.00)
        x_out_r = max(xs * 0.86, xs * 1.00)
        for iz in range(n_arc + 1):
            z = -clasp_half_l + (2.0 * clasp_half_l) * (iz / float(n_arc))
            yc = -5.60 + 0.067 * (z * z)
            y_bot = min(-5.64, yc - 0.24)
            y_top = yc + 0.21
            rail_rings.append([
                (x_in_r, y_bot, z),
                (x_in_r, y_top, z),
                (x_out_r, y_top - 0.02, z),
                (x_out_r, y_bot + 0.02, z),
            ])
        create_loft_rings(
            f"Clasp_SideRail_{slbl}_M_SteelPolished_GEO",
            rail_rings,
            parent=clasp_grp,
            cap_start=True,
            cap_end=True,
            bevel=0.014,
            segments=2,
            soft_angle=35.0,
        )

        # 3 micro-adjustment pin sockets / recessed pins along side rail
        for mi, mz in enumerate((-1.15, -0.82, -0.49)):
            ym = -5.60 + 0.067 * (mz * mz)
            poly_cyl(
                f"Clasp_MicroPin_{slbl}_{mi:02d}_M_SteelBrushed_GEO",
                (xs * 0.995, ym - 0.04, mz),
                0.036,
                0.024,
                parent=clasp_grp,
                sx=14,
                rot=(0.0, 0.0, 90.0),
                bevel=0.005,
                segments=2,
            )

        # Twin Release Push-Buttons protruding 0.12 cm cleanly on both sides (X = +-1.00..+-1.12)
        poly_box(
            f"Clasp_PushButtonBezel_{slbl}_M_SteelPolished_GEO",
            (xs * 0.98, -5.58, 0.0),
            (0.08, 0.24, 0.56),
            parent=clasp_grp,
            bevel=0.012,
            segments=2,
        )
        poly_box(
            f"Clasp_PushButton_{slbl}_M_SteelBrushed_GEO",
            (xs * 1.06, -5.58, 0.0),
            (0.14, 0.18, 0.44),
            parent=clasp_grp,
            bevel=0.014,
            segments=2,
        )

    # Flipped clasp safety lock tab seated flush along curved outer clasp bottom
    poly_box(
        "Clasp_SafetyLockFlip_M_SteelPolished_GEO",
        (0.0, -5.64, 1.36),
        (1.66, 0.14, 0.54),
        parent=clasp_grp,
        rot=(8.0, 0.0, 0.0),
        bevel=0.014,
        segments=2,
    )

    # Internal Folding Deployment Blades tucked cleanly inside clasp cavity (Y = -5.38..-5.16)
    poly_box("Clasp_InnerBaseBlade_M_SteelBrushed_GEO", (0.0, -5.30, 0.0), (1.56, 0.075, 2.95), parent=clasp_grp, bevel=0.012, segments=2)
    poly_box("Clasp_SwingBlade_A_M_SteelPolished_GEO", (-0.36, -5.21, 0.32), (0.68, 0.065, 2.15), parent=clasp_grp, rot=(-3.0, 0.0, 0.0), bevel=0.012, segments=2)
    poly_box("Clasp_SwingBlade_B_M_SteelPolished_GEO", (0.36, -5.21, -0.32), (0.68, 0.065, 2.15), parent=clasp_grp, rot=(3.0, 0.0, 0.0), bevel=0.012, segments=2)
    poly_cyl("Clasp_CenterHingePin_M_SteelPolished_GEO", (0.0, -5.24, 0.0), 0.055, 1.72, parent=clasp_grp, sx=16, rot=(0.0, 0.0, 90.0), bevel=0.008, segments=2)

    log("[Completion-Bracelet] Built 2 Solid Curved End-Links, 18 Articulated 3-Link Oyster Links & Folding Clasp.")
    return brac_grp, clasp_grp


# ===========================================================================
# 2. EXHIBITION SAPPHIRE CASEBACK & SKELETONIZED ROTOR (Caseback_GRP)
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

    # 1. Threaded 6-Notch Caseback Ring (Y = 0.00..0.14 cm, r_in = 1.62, r_out = 2.02 cm)
    # 216 angular stations (36 per 60 deg) so 6 semicircular wrench notches are crisp and smooth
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

        # Semicircular tool wrench notch centered every 60 deg (0, 60, 120, 180, 240, 300)
        mod60 = (ang * 180.0 / math.pi) % 60.0
        d_deg = min(mod60, 60.0 - mod60)
        s_arc = r_out * math.radians(d_deg)
        cut = notch_depth * math.sqrt(max(0.0, 1.0 - (s_arc / notch_r) ** 2)) if s_arc < notch_r else 0.0
        ro = r_out - cut

        # Stepped threaded caseback cross section around (r, y)
        prof = (
            (r_in, 0.025),
            (r_in + 0.04, 0.000),
            (ro - 0.04, 0.000),
            (ro, 0.030),
            (ro, 0.140),
            (r_in + 0.02, 0.140),
            (r_in + 0.02, 0.105),   # crystal gasket ledge top
            (r_in, 0.105),
        )
        row: list[int] = []
        for rr, yy in prof:
            cb_verts.append((rr * ca, yy, rr * sa))
            row.append(len(cb_verts) - 1)
        cb_rings.append(row)

    n_p = 8
    for si in range(n_theta):
        r0 = cb_rings[si]
        r1 = cb_rings[(si + 1) % n_theta]
        for p in range(n_p):
            pn = (p + 1) % n_p
            cb_faces.append([r0[p], r0[pn], r1[pn], r1[p]])

    create_mesh_openmaya("Caseback_NotchedRing_M_SteelBrushed_GEO", cb_verts, cb_faces, parent=cb_grp, soft_angle=35.0)

    # Polished inner decorative bezel ring framing rear sapphire crystal (r = 1.62..1.70, Y = 0.00..0.02)
    inner_trim = ((1.62, -0.004), (1.70, -0.004), (1.71, 0.015), (1.62, 0.015))
    create_revolved_profile("Caseback_InnerBezel_M_SteelPolished_GEO", inner_trim, radial_segs=72, parent=cb_grp, soft_angle=45.0)

    # 2. 6 Tiny Polished Caseback Screws (between wrench notches: 30, 90, 150, 210, 270, 330 deg)
    for ki in range(6):
        ang = math.radians(ki * 60.0 + 30.0)
        sx = 1.83 * math.cos(ang)
        sz = 1.83 * math.sin(ang)
        poly_cyl(
            f"Caseback_Screw_{ki:02d}_M_SteelPolished_GEO",
            (sx, 0.006, sz),
            0.052,
            0.020,
            parent=cb_grp,
            sx=18,
            bevel=0.005,
            segments=2,
        )

    # 3. Rear Sapphire Crystal (Y = 0.08 cm, radius = 1.64 cm, Mat_Sapphire_Glass, aiOpaque = 0)
    poly_cyl(
        "Caseback_RearCrystal_M_Sapphire_GEO",
        (0.0, 0.080, 0.0),
        1.64,
        0.040,
        parent=cb_grp,
        sx=72,
        bevel=0.006,
        segments=2,
    )

    # 4. Skeletonized Automatic Winding Rotor (Y ~ 0.15 cm, radius = 1.56 cm, half-moon weighted sector)
    rotor_grp = ensure_group("AutomaticRotor_GRP", cb_grp)

    # Central Ball-Bearing Hub (Mat_Steel_Polished + 7 micro bearing spheres)
    hub_prof = (
        (0.075, 0.116),
        (0.240, 0.116),
        (0.255, 0.135),
        (0.255, 0.180),
        (0.210, 0.188),
        (0.075, 0.188),
    )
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

    # Half-Moon Rotor spans theta = -15 deg .. +175 deg (leaves Tourbillon/barrel partially showcased in 360 views)
    ang_start = -15.0
    ang_end = 175.0
    n_seg_r = 42

    # Inner carrier collar ring (r = 0.24..0.38 cm, theta = -15..175 deg, Y = 0.136..0.168)
    collar_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        collar_pts.append((0.38 * math.cos(a), 0.38 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        collar_pts.append((0.23 * math.cos(a), 0.23 * math.sin(a)))
    create_prism_y("Rotor_InnerCollar_M_SteelBrushed_GEO", collar_pts, 0.136, 0.168, parent=rotor_grp, bevel=0.008, segments=2)

    # 4 Beveled Radial Spokes forming 3 true skeletonized triangular/trapezoidal windows (at -10, +50, +110, +170 deg)
    for si, sang_deg in enumerate((-10.0, 50.0, 110.0, 170.0)):
        sar = math.radians(sang_deg)
        r_mid = 0.85
        poly_box(
            f"Rotor_Spoke_{si:02d}_M_SteelBrushed_GEO",
            (r_mid * math.cos(sar), 0.152, r_mid * math.sin(sar)),
            (1.06, 0.032, 0.095),
            parent=rotor_grp,
            rot=(0.0, -sang_deg, 0.0),
            bevel=0.008,
            segments=2,
        )

    # Intermediate skeleton steel arc rib (r = 0.86..0.95) for authentic Geneva openworked look
    rib_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + 5.0 + (ang_end - ang_start - 10.0) * (k / float(n_seg_r)))
        rib_pts.append((0.95 * math.cos(a), 0.95 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + 5.0 + (ang_end - ang_start - 10.0) * (k / float(n_seg_r)))
        rib_pts.append((0.86 * math.cos(a), 0.86 * math.sin(a)))
    create_prism_y("Rotor_MidRib_M_SteelBrushed_GEO", rib_pts, 0.138, 0.164, parent=rotor_grp, bevel=0.006, segments=2)

    # Weighted Outer Brass/Gold Mass Rim (r = 1.32..1.56 cm, Y = 0.125..0.175 cm, Mat_Brass_Gears)
    mass_pts: list[tuple[float, float]] = []
    for k in range(n_seg_r + 1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        mass_pts.append((1.56 * math.cos(a), 1.56 * math.sin(a)))
    for k in range(n_seg_r, -1, -1):
        a = math.radians(ang_start + (ang_end - ang_start) * (k / float(n_seg_r)))
        mass_pts.append((1.31 * math.cos(a), 1.31 * math.sin(a)))
    create_prism_y("Rotor_GoldMassRim_M_Brass_GEO", mass_pts, 0.125, 0.175, parent=rotor_grp, bevel=0.012, segments=2)

    log("[Completion-Caseback] Built 6-Notch Caseback Ring, 6 Polished Screws, Rear Sapphire & Skeleton Gold/Steel Rotor.")
    return cb_grp


# ===========================================================================
# 3. GROUNDING AT Y = 0.0, 360-DEGREE CAMERAS, LIGHTS & SHADERS
# ===========================================================================


def ground_watch_on_base(geo_grp: str, watch_grp: str) -> float:
    """Reposition slate plinth below Y=0.0 so its top is ground plane and closed bracelet loop rests flush on Y=0.0."""
    # Remove old angled backrest supports meant for standalone bracelet-less case
    for old_p in (
        "Plinth_FrontCradlePad_M_Slate_GEO",
        "Plinth_FrontCradleStop_M_Slate_GEO",
        "Plinth_BackSupport_L_M_Slate_GEO",
        "Plinth_BackSupport_R_M_Slate_GEO",
        "Plinth_FrontGrooveBar_M_Slate_GEO",
    ):
        if cmds.objExists(old_p):
            cmds.delete(old_p)

    # Set clean upright resting pose (rotateX = 0 deg -> clasp bottom touches exact Y = 0.0 naturally!)
    set_srt(watch_grp, pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0))
    wbb = cmds.exactWorldBoundingBox(watch_grp)
    y_lift = -wbb[1]
    set_srt(watch_grp, pos=(0.0, y_lift, 0.0), rot=(0.0, 0.0, 0.0))

    # Reposition chamfered Dark Slate studio base block directly beneath Y = 0.0 (top surface = Y = 0.0)
    if cmds.objExists("Plinth_BaseBlock_M_Slate_GEO"):
        pbb = cmds.exactWorldBoundingBox("Plinth_BaseBlock_M_Slate_GEO")
        cy = cmds.getAttr("Plinth_BaseBlock_M_Slate_GEO.translateY")
        cmds.setAttr("Plinth_BaseBlock_M_Slate_GEO.translateY", cy - pbb[4])
        cmds.setAttr("Plinth_BaseBlock_M_Slate_GEO.scale", 1.4, 1.0, 1.4, type="double3")
    else:
        plinth_grp = ensure_group("Plinth_GRP", geo_grp)
        poly_box("Plinth_BaseBlock_M_Slate_GEO", (0.0, -0.60, 0.0), (14.0, 1.20, 14.0), parent=plinth_grp, bevel=0.065, segments=2)

    wbb_after = cmds.exactWorldBoundingBox(watch_grp)
    log(f"[Completion-Grounding] Grounded Watch_Assembly_GRP flush on Y={wbb_after[1]:.4f} cm (top Y={wbb_after[4]:.3f} cm).")
    return y_lift


def assign_existing_shaders(root: str = SCENE_ROOT) -> dict[str, int]:
    """Re-assign existing macro Arnold shading groups cleanly via allPaths=True, long=True (0 on lambert1)."""
    lib = {
        "SteelBrushed": "SG_Steel_Brushed",
        "SteelPolished": "SG_Steel_Polished",
        "Brass": "SG_Brass_Gears",
        "BluedSteel": "SG_Blued_Steel",
        "Ruby": "SG_Ruby_Jewel",
        "Sapphire": "SG_Sapphire_Glass",
        "DarkMainplate": "SG_Dark_Mainplate",
        "Slate": "SG_Slate_Plinth",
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

    log(f"[Completion-Shaders] Assigned Arnold PBR shaders across {count} mesh instance paths (0 on lambert1).")
    return {sg: len(p) for sg, p in buckets.items()}


def update_studio_lighting_and_cameras(root: str = SCENE_ROOT, y_lift: float = 5.84) -> None:
    """Adjust studio lights & 4+1 macro cameras to showcase the full 360-degree bracelet, clasp & caseback."""
    watch_mid = (0.0, y_lift * 0.56, 0.0)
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

    # Update studio softbox heights, aims, exposures AND preserve exact softbox scales (crucial for aiNormalize=0!)
    if cmds.objExists("SkyDome_StudioShape"):
        safe_set_attr("SkyDome_StudioShape", "intensity", 0.85)
    light_updates = (
        ("Key_Softbox_Warm", (-15.5, 8.5, 11.5), (0.0, 4.5, 0.0), (20.0, 24.0, 1.0), 1.05, 0.54),
        ("Rim_Strip_Cool", (19.0, 5.0, -6.5), (0.0, 4.2, 0.0), (16.0, 26.0, 1.0), 1.00, 0.54),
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

    # Update existing 4 macro cameras cleanly for 360 framing + add 5th Caseback_3Q camera
    cam_specs = (
        ("Cam_Hero_3Q", (21.5, 27.5, 24.5), (0.0, 3.55, 0.0), 85.0, False),
        ("Cam_Macro_Tourbillon", (1.45, y_lift + 3.20, 2.30), tourb_ctr, 90.0, True),
        ("Cam_Top_Dial", (0.0, y_lift + 27.0, 0.25), dial_ctr, 85.0, False),
        ("Cam_Side_Crown", (40.5, 5.2, 5.5), (0.0, 3.35, 0.0), 85.0, False),
        ("Cam_Caseback_3Q", (13.5, 0.75, -5.2), (0.0, 5.55, 0.0), 62.0, False),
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

    log("[Completion-Cameras] Framed Key/Rim/Fill lights and 5 macro cameras (incl. Cam_Caseback_3Q).")


# ===========================================================================
# 4. AUDIT & VERIFICATION RENDERING
# ===========================================================================


def audit_complete_watch(root: str = SCENE_ROOT) -> dict[str, object]:
    errors: list[str] = []

    allowed = {"persp", "top", "front", "side", root}
    orphans = [t for t in (cmds.ls(assemblies=True) or []) if t not in allowed]
    if orphans:
        errors.append(f"Orphaned world assemblies: {orphans}")

    req_groups = (
        f"{root}|GEO_GRP|Watch_Assembly_GRP|Bracelet_GRP",
        f"{root}|GEO_GRP|Watch_Assembly_GRP|Clasp_GRP",
        f"{root}|GEO_GRP|Watch_Assembly_GRP|Caseback_GRP",
    )
    for g in req_groups:
        if not cmds.objExists(g):
            errors.append(f"Missing required completion group: {g}")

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

    # Verify bracelet link & lug articulation alignment cleanly
    link_count = len(cmds.ls("Link_*_*_GRP", type="transform") or [])
    if link_count != 18:
        errors.append(f"Expected 18 articulated links (Link_*_*_GRP), found {link_count}")

    report = {
        "errors": errors,
        "visible_meshes": len(visible_meshes),
        "total_mesh_paths": len(all_meshes),
        "on_lambert1": len(on_lambert1),
        "link_assemblies": link_count,
        "front_crystal_opaque0": [cmds.getAttr(f"{m}.aiOpaque") for m in front_crys],
        "rear_crystal_opaque0": [cmds.getAttr(f"{m}.aiOpaque") for m in rear_crys],
        "watch_bounds_cm": tuple(round(v, 3) for v in wbb),
    }

    print("=== TOURBILLON WATCH COMPLETION AUDIT ===", flush=True)
    print(f"  Visible Meshes             : {report['visible_meshes']} (total paths: {report['total_mesh_paths']})", flush=True)
    print(f"  Articulated Links          : {report['link_assemblies']}", flush=True)
    print(f"  Meshes on lambert1         : {report['on_lambert1']}", flush=True)
    print(f"  Front / Rear Sapphire Opaq : {report['front_crystal_opaque0']} / {report['rear_crystal_opaque0']}", flush=True)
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
        ("Cam_Hero_3Q", "complete_hero_3q"),
        ("Cam_Side_Crown", "complete_side_crown"),
        ("Cam_Caseback_3Q", "complete_caseback_3q"),
        ("Cam_Top_Dial", "complete_top_dial"),
        ("Cam_Macro_Tourbillon", "complete_macro_tourbillon"),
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
        build_bracelet_and_clasp(watch_grp, tmpl_grp)
        build_exhibition_caseback(watch_grp)
        y_lift = ground_watch_on_base(geo_grp, watch_grp)
        assign_existing_shaders(SCENE_ROOT)
        if cmds.objExists(f"{SCENE_ROOT}|CAMERAS_GRP"):
            update_studio_lighting_and_cameras(SCENE_ROOT, y_lift=y_lift)

    report = audit_complete_watch(SCENE_ROOT)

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

    vdir = None if os.environ.get("WATCH_COMPLETE_SKIP_RENDER") == "1" else os.environ.get("WATCH_COMPLETE_DIR", RENDER_DIR)
    vw = int(os.environ.get("WATCH_COMPLETE_W", "960"))
    vh = int(os.environ.get("WATCH_COMPLETE_H", "540"))
    vaa = int(os.environ.get("WATCH_COMPLETE_AA", "2"))
    vwf = os.environ.get("WATCH_COMPLETE_WF", "0") == "1"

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
