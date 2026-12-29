"""Procedural Autodesk Maya 2024 + Arnold Builder for the Luxury Mechanical Skeleton Tourbillon Watch
(MODEL & SHADERS ONLY — ZERO lights, cameras, AOVs, or rendering).

Usage in Maya 2024 (mayapy / Script Editor / maya-mcp script.execute):
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_tourbillon_watch
    build_tourbillon_watch.build_all()
"""

from __future__ import annotations

import contextlib
import math
import os
from typing import Sequence

import maya.api.OpenMaya as om
import maya.cmds as cmds


# ===========================================================================
# 1. REAL-WORLD CENTIMETER BLUEPRINT (Y-Up, Origin at Plinth Ground Center)
# ===========================================================================

SCENE_ROOT = "Watch_ROOT"
OUTPUT_SCENE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes", "SkeletonWatch_Tourbillon_ModelAndTex.ma")

# Watch Case Blueprint (42 mm = 4.20 cm outer diameter)
CASE_OUTER_R = 2.10
CASE_HEIGHT = 0.95
CAVITY_R = 1.78
CRYSTAL_APEX_Y = 1.15
WATCH_TILT_X_DEG = 28.0

# Key Sub-Assembly Centers inside Watch_Assembly_GRP (flat local space)
MAINPLATE_R = 1.74
MAINPLATE_Y = 0.24

# Movement Coordinates (12 o'clock = -Z, 6 o'clock = +Z, 3 o'clock = +X, 9 o'clock = -X)
BARREL_POS = (0.0, -0.82)       # 12 o'clock, radius = 0.62 cm (48 teeth)
CENTER_POS = (0.0, 0.0)         # Center, radius = 0.50 cm (40 teeth) + pinion r=0.20 (16 teeth)
# Third Wheel (2:30 o'clock): r = 0.36, d = 0.50 + 0.36 = 0.86 from Center
THIRD_ANGLE_RAD = math.radians(-10.0)
THIRD_POS = (0.86 * math.cos(THIRD_ANGLE_RAD), 0.86 * math.sin(THIRD_ANGLE_RAD))
# Fourth Wheel (8:30 o'clock): r = 0.30, d = 0.50 + 0.30 = 0.80 from Center
FOURTH_ANGLE_RAD = math.radians(195.0)
FOURTH_POS = (0.80 * math.cos(FOURTH_ANGLE_RAD), 0.80 * math.sin(FOURTH_ANGLE_RAD))
# Fifth / Intermediate Wheel (10:15 o'clock): r = 0.24, d = 0.30 + 0.24 = 0.54 from Fourth Wheel
FIFTH_REL_ANGLE = math.radians(-112.0)
FIFTH_POS = (
    FOURTH_POS[0] + 0.54 * math.cos(FIFTH_REL_ANGLE),
    FOURTH_POS[1] + 0.54 * math.sin(FIFTH_REL_ANGLE),
)
# Winding Pinion at 3 o'clock connecting crown stem to Third Wheel
WIND_POS = (THIRD_POS[0] + (0.36 + 0.24) * math.cos(math.radians(14.0)), THIRD_POS[1] + (0.36 + 0.24) * math.sin(math.radians(14.0)))

# 6 o'clock Flying Tourbillon
TOURB_POS = (0.0, 0.86)         # Z = +0.86 cm
TOURB_CAGE_R = 0.52
TOURB_BALANCE_R = 0.44

# Display Plinth
PLINTH_W = 10.0
PLINTH_D = 10.0
PLINTH_H = 1.20


# ===========================================================================
# 2. MANDATORY MAYA 2024 SAFE API HELPERS & MATH
# ===========================================================================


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
    """Set absolute transform channels directly (never xform objectSpace)."""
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


def srgb_to_acescg(r: float, g: float, b: float) -> tuple[float, float, float]:
    def _inv(c: float) -> float:
        c = max(0.0, min(1.0, float(c)))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    lr, lg, lb = _inv(r), _inv(g), _inv(b)
    ar = 0.613097 * lr + 0.339523 * lg + 0.047379 * lb
    ag = 0.070194 * lr + 0.916354 * lg + 0.013452 * lb
    ab = 0.020616 * lr + 0.109570 * lg + 0.869815 * lb
    return (max(0.0, ar), max(0.0, ag), max(0.0, ab))


# ===========================================================================
# 3. HARD-SURFACE PRIMITIVES (Beveled, Clean UVs, Ch=False, .vtx Safe)
# ===========================================================================


def _sanitize_uvs(node: str) -> None:
    """Prevent Maya 2024 polyBevel3 NaN UVs on cylindrical/revolved shapes."""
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
    bevel: float = 0.010,
    segments: int = 2,
    subdivs: tuple[int, int, int] = (1, 1, 1),
    soft_angle: float = 35.0,
) -> str:
    name = clean_name(name)
    sx, sy, sz = max(0.008, float(size[0])), max(0.008, float(size[1])), max(0.008, float(size[2]))
    node = cmds.polyCube(
        name=name,
        width=sx,
        height=sy,
        depth=sz,
        subdivisionsX=subdivs[0],
        subdivisionsY=subdivs[1],
        subdivisionsZ=subdivs[2],
        constructionHistory=False,
    )[0]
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
    sy: int = 1,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.008,
    segments: int = 2,
    soft_angle: float = 42.0,
) -> str:
    name = clean_name(name)
    r, h = max(0.006, float(radius)), max(0.006, float(height))
    node = cmds.polyCylinder(
        name=name,
        radius=r,
        height=h,
        subdivisionsX=sx,
        subdivisionsY=sy,
        subdivisionsCaps=1,
        constructionHistory=False,
    )[0]
    _bevel_node(node, bevel, segments, min(r, h))
    cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    set_srt(node, pos=center, rot=rot)
    if parent:
        node = safe_parent(node, parent)
    return node


def poly_torus(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    section_radius: float,
    parent: str | None = None,
    sx: int = 36,
    sy: int = 12,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> str:
    name = clean_name(name)
    node = cmds.polyTorus(
        name=name,
        radius=max(0.008, float(radius)),
        sectionRadius=max(0.004, float(section_radius)),
        subdivisionsX=sx,
        subdivisionsY=sy,
        constructionHistory=False,
    )[0]
    cmds.polySoftEdge(node, angle=60.0, constructionHistory=False)
    set_srt(node, pos=center, rot=rot)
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
    soft_angle: float = 35.0,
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
        _bevel_node(node, bevel, segments, 0.25)
    cmds.polySoftEdge(node, angle=soft_angle, constructionHistory=False)
    return node


def create_revolved_profile(
    name: str,
    profile_ry: Sequence[tuple[float, float]],
    radial_segs: int = 72,
    parent: str | None = None,
    soft_angle: float = 42.0,
) -> str:
    """Revolve a closed 2D (r, y) loop 360 degrees around the Y-axis into a watertight mesh."""
    n_prof = len(profile_ry)
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []

    area = sum(
        profile_ry[i][0] * profile_ry[(i + 1) % n_prof][1]
        - profile_ry[(i + 1) % n_prof][0] * profile_ry[i][1]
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


def create_prism_y(
    name: str,
    profile_xz: Sequence[tuple[float, float]],
    y0: float,
    y1: float,
    parent: str | None = None,
    bevel: float = 0.008,
    segments: int = 2,
    soft_angle: float = 35.0,
) -> str:
    """Extrude a closed 2D (x, z) contour vertically from y0 to y1."""
    n = len(profile_xz)
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    for x, z in profile_xz:
        verts.append((float(x), float(y0), float(z)))
    for x, z in profile_xz:
        verts.append((float(x), float(y1), float(z)))

    area = sum(
        profile_xz[i][0] * profile_xz[(i + 1) % n][1]
        - profile_xz[(i + 1) % n][0] * profile_xz[i][1]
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
    return create_mesh_openmaya(name, verts, faces, parent=parent, bevel=bevel, segments=segments, soft_angle=soft_angle)


def create_loft_rings(
    name: str,
    rings: Sequence[Sequence[tuple[float, float, float]]],
    parent: str | None = None,
    cap_start: bool = True,
    cap_end: bool = True,
    soft_angle: float = 55.0,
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
    return create_mesh_openmaya(name, verts, faces, parent=parent, soft_angle=soft_angle)


# ===========================================================================
# 4. PARAMETRIC SPUR GEAR GENERATOR (Involute-Style Teeth, Web & Spokes)
# ===========================================================================


def create_gear(
    name: str,
    radius: float,
    teeth: int,
    thickness: float,
    spokes: int = 5,
    hole_r: float = 0.08,
    mat_tag: str = "Brass",
    parent: str | None = None,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot_y: float = 0.0,
) -> str:
    """Create a multi-part spoked watch wheel (toothed outer ring + recessed spokes + central hub)."""
    gear_grp = ensure_group(name, parent)
    set_srt(gear_grp, pos=center, rot=(0.0, rot_y, 0.0))

    m = (2.0 * radius) / max(8, teeth)
    addendum = min(0.032, m * 0.80)
    dedendum = min(0.038, m * 0.95)
    r_tip = radius + addendum
    r_root = max(hole_r + 0.06, radius - dedendum)
    rim_w = max(0.035, min(0.085, radius * 0.16))
    r_rim_in = max(hole_r + 0.03, r_root - rim_w)
    hub_r = min(r_rim_in - 0.02, max(hole_r + 0.035, radius * 0.24))

    # 1. Toothed Outer Ring (4*teeth quad segments around circumference)
    # Build top and bottom annular strips cleanly with zero self-intersection
    n_seg = teeth * 4
    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    hy = thickness * 0.5

    outer_bot: list[int] = []
    outer_top: list[int] = []
    inner_bot: list[int] = []
    inner_top: list[int] = []

    step_ang = 2.0 * math.pi / teeth
    for ti in range(teeth):
        a0 = ti * step_ang
        # 4 profile angles per tooth: root_start, tip_start, tip_end, root_end
        sub_angs = (
            a0 + step_ang * 0.08,
            a0 + step_ang * 0.24,
            a0 + step_ang * 0.52,
            a0 + step_ang * 0.68,
        )
        sub_radii = (r_root, r_tip, r_tip, r_root)
        for ang, rr in zip(sub_angs, sub_radii):
            ca, sa = math.cos(ang), math.sin(ang)
            outer_bot.append(len(verts))
            verts.append((rr * ca, -hy, rr * sa))
            outer_top.append(len(verts))
            verts.append((rr * ca, hy, rr * sa))
            inner_bot.append(len(verts))
            verts.append((r_rim_in * ca, -hy, r_rim_in * sa))
            inner_top.append(len(verts))
            verts.append((r_rim_in * ca, hy, r_rim_in * sa))

    for i in range(n_seg):
        inext = (i + 1) % n_seg
        # Top cap
        faces.append([inner_top[i], inner_top[inext], outer_top[inext], outer_top[i]])
        # Bottom cap
        faces.append([outer_bot[i], outer_bot[inext], inner_bot[inext], inner_bot[i]])
        # Outer tooth perimeter
        faces.append([outer_bot[i], outer_top[i], outer_top[inext], outer_bot[inext]])
        # Inner rim wall
        faces.append([inner_top[i], inner_bot[i], inner_bot[inext], inner_top[inext]])

    create_mesh_openmaya(f"{name}_Rim_M_{mat_tag}_GEO", verts, faces, parent=gear_grp, soft_angle=25.0)

    # 2. Recessed Central Hub Ring (from hole_r to hub_r)
    if hub_r > hole_r + 0.008:
        hub_prof = (
            (hole_r, -hy * 0.92),
            (hub_r, -hy * 0.92),
            (hub_r, hy * 0.92),
            (hole_r, hy * 0.92),
        )
        create_revolved_profile(f"{name}_Hub_M_{mat_tag}_GEO", hub_prof, radial_segs=24, parent=gear_grp, soft_angle=35.0)

    # 3. Beveled Radial Spokes bridging hub_r to r_rim_in (slightly recessed thickness for crisp watchmaker depth)
    spoke_len = r_rim_in - hub_r + 0.024
    if spokes > 0 and spoke_len > 0.015:
        spoke_w = max(0.022, min(0.065, radius * 0.14))
        spoke_h = max(0.012, thickness * 0.68)
        spoke_r_mid = 0.5 * (hub_r + r_rim_in)
        for si in range(spokes):
            ang_deg = si * (360.0 / spokes)
            ang_r = math.radians(ang_deg)
            sx = spoke_r_mid * math.cos(ang_r)
            sz = spoke_r_mid * math.sin(ang_r)
            poly_box(
                f"{name}_Spoke_{si:02d}_M_{mat_tag}_GEO",
                (sx, 0.0, sz),
                (spoke_len, spoke_h, spoke_w),
                parent=gear_grp,
                rot=(0.0, -ang_deg, 0.0),
                bevel=min(0.006, spoke_w * 0.18),
                segments=2,
            )

    return gear_grp


def meshed_rotation_y(c1: tuple[float, float], c2: tuple[float, float], n1: int, rot1_deg: float, n2: int) -> float:
    """Compute exact rotY for gear 2 so its teeth interleave cleanly into gear 1's tooth spaces."""
    dx = c2[0] - c1[0]
    dz = c2[1] - c1[1]
    theta12 = math.degrees(math.atan2(-dz, dx))  # Maya rotY angle to vector
    # Gear 1 tooth 0 starts at local angle (0.38 * 360 / n1) in XZ (+X -> +Z, negative rotY)
    tooth_center_off1 = 0.38 * (360.0 / n1)
    tooth_center_off2 = 0.38 * (360.0 / n2)
    # Relative angle of contact line on gear 1 & gear 2
    phi1 = theta12 - rot1_deg - tooth_center_off1
    step1 = 360.0 / n1
    step2 = 360.0 / n2
    # Nearest tooth/valley phase on gear 1 -> gear 2 needs valley (k + 0.5)*step2 opposite theta12
    phase1_norm = (phi1 % step1) / step1
    return (theta12 + 180.0) - tooth_center_off2 - (phase1_norm + 0.5) * step2


# ===========================================================================
# 5. PART A: CASE, BEZEL, LUGS & KNURLED CROWN (Case_GRP)
# ===========================================================================


def build_case_and_lugs(watch_grp: str, tmpl_grp: str) -> str:
    """Build 4.2 cm multi-stepped case, bezel, exhibition back, 4 faceted lugs, spring bars & crown."""
    grp = ensure_group("Case_GRP", watch_grp)

    # 1. Main Mid-Case Band (r_in = 1.78, r_out = 2.10, Y = 0.14..0.78)
    mid_prof = (
        (CAVITY_R, 0.14),
        (2.04, 0.14),
        (2.10, 0.22),
        (2.10, 0.44),
        (2.06, 0.46),   # subtle mid-case waist groove
        (2.10, 0.48),
        (2.10, 0.72),
        (2.05, 0.78),
        (CAVITY_R, 0.78),
    )
    create_revolved_profile("Case_MidBand_M_SteelBrushed_GEO", mid_prof, radial_segs=72, parent=grp, soft_angle=35.0)

    # 2. Recessed Exhibition Caseback Ring (Y = 0.00..0.14) + Back Sapphire Window
    back_prof = (
        (1.60, 0.02),
        (1.98, 0.00),
        (2.04, 0.05),
        (2.04, 0.14),
        (1.60, 0.14),
    )
    create_revolved_profile("Case_BackRing_M_SteelBrushed_GEO", back_prof, radial_segs=72, parent=grp, soft_angle=32.0)
    poly_cyl("Case_BackCrystal_M_Sapphire_GEO", (0.0, 0.07, 0.0), 1.62, 0.05, parent=grp, sx=64, bevel=0.006, segments=2)

    # 6 Caseback Micro-Screws around r = 1.84 cm
    cb_screw_tmpl = ensure_group("CasebackScrew_TMPL", tmpl_grp)
    cmds.setAttr(f"{cb_screw_tmpl}.visibility", 0)
    poly_cyl("CBScrew_Head_M_BluedSteel_GEO", (0.0, 0.0, 0.0), 0.048, 0.018, parent=cb_screw_tmpl, sx=16, bevel=0.005, segments=2)
    for i in range(6):
        ang = math.radians(i * 60.0 + 30.0)
        instance_template(cb_screw_tmpl, f"CasebackScrew_{i:02d}_INST", grp, pos=(1.84 * math.cos(ang), 0.012, 1.84 * math.sin(ang)))

    # 3. Mirror-Polished Stepped Top Bezel (inner r = 1.78, outer r = 2.06, Y = 0.78..0.98)
    bezel_prof = (
        (1.74, 0.78),
        (2.06, 0.78),
        (2.06, 0.82),
        (2.01, 0.86),
        (1.86, 0.96),
        (1.80, 0.98),
        (1.76, 0.96),
        (1.76, 0.92),
        (1.74, 0.92),
    )
    create_revolved_profile("Case_TopBezel_M_SteelPolished_GEO", bezel_prof, radial_segs=72, parent=grp, soft_angle=45.0)

    # 4. 4 Faceted Lugs at (+-1.12, +-Z) extending to Z = +-2.55 cm + Spring Bars
    lugs_grp = ensure_group("Case_Lugs_GRP", grp)
    lug_tmpl = ensure_group("FacetedLug_TMPL", tmpl_grp)
    cmds.setAttr(f"{lug_tmpl}.visibility", 0)
    # Local space: root tucked inside case at Z = -0.10..0.0 (placed at |Z| = 1.92), tip at Z = +0.63 (2.55)
    # Faceted chamfered lug body lofted along 4 stations from case shoulder to downward-angled lug horn!
    lug_rings = (
        # Root at case wall (width 0.34, height Y = 0.14..0.76)
        ((-0.17, 0.14, -0.14), (0.17, 0.14, -0.14), (0.14, 0.74, -0.14), (0.0, 0.78, -0.14), (-0.14, 0.74, -0.14)),
        # Mid shoulder
        ((-0.15, 0.12, 0.18), (0.15, 0.12, 0.18), (0.12, 0.60, 0.18), (0.0, 0.64, 0.18), (-0.12, 0.60, 0.18)),
        # Tapered fore-lug
        ((-0.12, 0.06, 0.48), (0.12, 0.06, 0.48), (0.09, 0.36, 0.48), (0.0, 0.40, 0.48), (-0.09, 0.36, 0.48)),
        # Faceted tip (at Z = 1.92 + 0.63 = 2.55 cm!)
        ((-0.09, 0.02, 0.63), (0.09, 0.02, 0.63), (0.06, 0.18, 0.63), (0.0, 0.21, 0.63), (-0.06, 0.18, 0.63)),
    )
    create_loft_rings("Lug_Horn_M_SteelPolished_GEO", lug_rings, parent=lug_tmpl, cap_start=True, cap_end=True, soft_angle=22.0)

    for z_sgn, z_lbl, rot_y in ((-1.0, "12", 180.0), (1.0, "06", 0.0)):
        for x_sgn, x_lbl in ((-1.0, "L"), (1.0, "R")):
            instance_template(
                lug_tmpl,
                f"Lug_{z_lbl}_{x_lbl}_INST",
                lugs_grp,
                pos=(x_sgn * 1.12, 0.0, z_sgn * 1.92),
                rot=(0.0, rot_y, 0.0),
            )
        # Cylindrical Spring Bar spanning between each lug pair (X = -1.04..+1.04)
        poly_cyl(
            f"SpringBar_{z_lbl}_M_SteelPolished_GEO",
            (0.0, 0.14, z_sgn * 2.34),
            0.055,
            2.12,
            parent=lugs_grp,
            sx=16,
            rot=(0.0, 0.0, 90.0),
            bevel=0.008,
            segments=2,
        )
        for xs, clbl in ((-1.0, "L"), (1.0, "R")):
            poly_cyl(
                f"SpringCollar_{z_lbl}_{clbl}_M_SteelPolished_GEO",
                (xs * 0.96, 0.14, z_sgn * 2.34),
                0.072,
                0.10,
                parent=lugs_grp,
                sx=16,
                rot=(0.0, 0.0, 90.0),
                bevel=0.008,
                segments=2,
            )

    # 5. Knurled Winding Crown & Twin Sculpted Crown Guards at 3 o'clock (X = +2.28 cm)
    crown_grp = ensure_group("CrownAndGuards_GRP", grp)
    # Winding stem tube into case
    poly_cyl("Crown_StemTube_M_SteelPolished_GEO", (2.06, 0.46, 0.0), 0.12, 0.34, parent=crown_grp, sx=20, rot=(0.0, 0.0, 90.0), bevel=0.008, segments=2)
    # Main cylindrical crown body (radius = 0.32..0.34, length = 0.30 centered at X = 2.28)
    poly_cyl("Crown_Body_M_SteelPolished_GEO", (2.28, 0.46, 0.0), 0.315, 0.30, parent=crown_grp, sx=36, rot=(0.0, 0.0, 90.0), bevel=0.014, segments=2)
    # Recessed blued-steel crown end medallion
    poly_cyl("Crown_EndCap_M_BluedSteel_GEO", (2.432, 0.46, 0.0), 0.17, 0.018, parent=crown_grp, sx=24, rot=(0.0, 0.0, 90.0), bevel=0.006, segments=2)

    # 28 Radial Fluted Grip Ridges around crown circumference (r = 0.32..0.34)
    flute_tmpl = ensure_group("CrownFlute_TMPL", tmpl_grp)
    cmds.setAttr(f"{flute_tmpl}.visibility", 0)
    poly_box("CrownFlute_Rib_M_SteelBrushed_GEO", (0.0, 0.0, 0.0), (0.24, 0.036, 0.028), parent=flute_tmpl, bevel=0.006, segments=2)
    for fi in range(28):
        ang_deg = fi * (360.0 / 28.0)
        ang_r = math.radians(ang_deg)
        fy = 0.46 + 0.326 * math.cos(ang_r)
        fz = 0.326 * math.sin(ang_r)
        instance_template(flute_tmpl, f"CrownFlute_{fi:02d}_INST", crown_grp, pos=(2.28, fy, fz), rot=(ang_deg, 0.0, 0.0))

    # Twin Sculpted Bevel-Edged Crown Guards flanking crown at Z = +-0.44 cm
    for zs, glbl in ((-1.0, "N"), (1.0, "S")):
        guard_prof = (
            (1.94, zs * 0.30),
            (2.26, zs * 0.36),
            (2.36, zs * 0.44),
            (2.28, zs * 0.54),
            (1.94, zs * 0.56),
        )
        create_prism_y(f"CrownGuard_{glbl}_M_SteelBrushed_GEO", guard_prof, 0.24, 0.68, parent=crown_grp, bevel=0.015, segments=2)

    log("[Part A] Built 4.2 cm Case, Stepped Bezel, 4 Faceted Lugs, Spring Bars, 28-Flute Crown & Guards.")
    return grp


# ===========================================================================
# 6. PART B: SKELETON MOVEMENT, GEARS, TOURBILLON, JEWELS & MICRO-SCREWS
# ===========================================================================


def _build_spiral_hairspring(parent: str, center: tuple[float, float, float]) -> str:
    """Create a procedural 6-coil Archimedean spiral blued-steel hairspring via OpenMaya."""
    coils = 6.0
    n_pts = 180
    r_start = 0.065
    r_end = 0.275
    half_w = 0.007
    half_h = 0.016

    rings: list[list[tuple[float, float, float]]] = []
    for i in range(n_pts + 1):
        t = i / float(n_pts)
        theta = t * coils * 2.0 * math.pi
        rr = r_start + (r_end - r_start) * t
        px = center[0] + rr * math.cos(theta)
        pz = center[2] + rr * math.sin(theta)
        # Radial normal (cos, 0, sin) gives ribbon cross-section cleanly
        nx = math.cos(theta)
        nz = math.sin(theta)
        ring = [
            (px - nx * half_w, center[1] - half_h, pz - nz * half_w),
            (px + nx * half_w, center[1] - half_h, pz + nz * half_w),
            (px + nx * half_w, center[1] + half_h, pz + nz * half_w),
            (px - nx * half_w, center[1] + half_h, pz - nz * half_w),
        ]
        rings.append(ring)

    return create_loft_rings("Tourbillon_Hairspring_M_BluedSteel_GEO", rings, parent=parent, cap_start=True, cap_end=True, soft_angle=35.0)


def _build_micro_screw_template(tmpl_grp: str) -> str:
    """Build a domed blued-steel micro-screw head with an actual recessed screwdriver slot."""
    tmpl = ensure_group("BluedMicroScrew_TMPL", tmpl_grp)
    cmds.setAttr(f"{tmpl}.visibility", 0)

    r = 0.055
    slot_hw = 0.009
    # Screw base disk (below slot floor)
    poly_cyl("ScrewBase_M_BluedSteel_GEO", (0.0, 0.008, 0.0), r, 0.016, parent=tmpl, sx=20, bevel=0.004, segments=2)

    # Two raised D-shaped domed cheeks flanking the crisp screwdriver slot (|z| > slot_hw)
    for zs, lbl in ((-1.0, "A"), (1.0, "B")):
        d_prof: list[tuple[float, float]] = []
        ang_start = math.asin(slot_hw / r)
        for i in range(11):
            ang = ang_start + (math.pi - 2.0 * ang_start) * (i / 10.0)
            d_prof.append((r * 0.94 * math.cos(ang), zs * r * 0.94 * math.sin(ang)))
        create_prism_y(f"ScrewCheek_{lbl}_M_BluedSteel_GEO", d_prof, 0.014, 0.032, parent=tmpl, bevel=0.005, segments=2)

    return tmpl


def _build_ruby_chaton_template(tmpl_grp: str) -> str:
    """Create a synthetic ruby jewel bearing seated inside a beveled gold chaton setting."""
    tmpl = ensure_group("RubyChaton_TMPL", tmpl_grp)
    cmds.setAttr(f"{tmpl}.visibility", 0)

    # Gold chaton bezel cup (r = 0.068..0.102)
    chaton_prof = (
        (0.064, 0.0),
        (0.102, 0.0),
        (0.102, 0.022),
        (0.088, 0.038),
        (0.068, 0.038),
        (0.064, 0.014),
    )
    create_revolved_profile("Chaton_Cup_M_Brass_GEO", chaton_prof, radial_segs=28, parent=tmpl, soft_angle=35.0)
    # Translucent crimson ruby bearing (domed torus + core disc)
    poly_torus("Ruby_Ring_M_Ruby_GEO", (0.0, 0.024, 0.0), 0.044, 0.024, parent=tmpl, sx=24, sy=12)
    poly_cyl("Ruby_Core_M_Ruby_GEO", (0.0, 0.024, 0.0), 0.042, 0.026, parent=tmpl, sx=20, bevel=0.006, segments=2)
    return tmpl


def build_movement(watch_grp: str, tmpl_grp: str) -> str:
    """Build skeletonized mainplate, interlocking gears, 6 o'clock tourbillon, bridges, jewels & screws."""
    grp = ensure_group("Movement_GRP", watch_grp)

    # 1. Skeletonized Mainplate (Y = 0.18..0.28 cm, r = 1.74 cm with 4 geometric window cutouts)
    mp_grp = ensure_group("Mainplate_GRP", grp)
    mp_ring_prof = (
        (1.48, 0.18),
        (MAINPLATE_R, 0.18),
        (MAINPLATE_R, 0.28),
        (1.52, 0.28),
        (1.48, 0.25),
    )
    create_revolved_profile("Mainplate_OuterRing_M_DarkMainplate_GEO", mp_ring_prof, radial_segs=72, parent=mp_grp, soft_angle=32.0)

    # Central spine & structural spoke ribs creating 4 large asymmetric skeleton window cutouts
    poly_cyl("Mainplate_CenterHub_M_DarkMainplate_GEO", (0.0, 0.23, 0.0), 0.28, 0.09, parent=mp_grp, sx=28, bevel=0.008, segments=2)
    poly_box("Mainplate_SpineNS_M_DarkMainplate_GEO", (0.0, 0.22, -0.66), (0.34, 0.08, 1.88), parent=mp_grp, bevel=0.010, segments=2)
    # 4 radial ribs supporting gear pivot pads (clearing the r=0.50 Tourbillon aperture at Z=+0.86)
    for rib_tag, x0, z0, x1, z1, rw in (
        ("Rib_E", 0.0, 0.0, 1.56, -0.08, 0.24),
        ("Rib_W", 0.0, 0.0, -1.56, -0.28, 0.24),
        ("Rib_NW", -0.68, -0.34, -1.48, -0.78, 0.20),
        ("Rib_SE", 0.56, 0.86, 1.50, 0.86, 0.20),
        ("Rib_SW", -1.50, 0.86, -0.56, 0.86, 0.20),
    ):
        dx, dz = x1 - x0, z1 - z0
        ln = math.hypot(dx, dz)
        ang_deg = math.degrees(math.atan2(dz, dx))
        poly_box(
            f"Mainplate_{rib_tag}_M_DarkMainplate_GEO",
            (0.5 * (x0 + x1), 0.22, 0.5 * (z0 + z1)),
            (ln, 0.08, rw),
            parent=mp_grp,
            rot=(0.0, -ang_deg, 0.0),
            bevel=0.010,
            segments=2,
        )
    # Lower tourbillon crossbar holding lower ruby jewel at Z=+0.86
    poly_box("Mainplate_TourbCrossbar_M_DarkMainplate_GEO", (0.0, 0.225, 0.86), (1.08, 0.055, 0.16), parent=mp_grp, bevel=0.008, segments=2)
    # Tourbillon lower framing ring on mainplate (Z = +0.86)
    tourb_seat = (
        (0.50, 0.18),
        (0.64, 0.18),
        (0.64, 0.28),
        (0.50, 0.28),
    )
    t_seat = create_revolved_profile("Mainplate_TourbRing_M_DarkMainplate_GEO", tourb_seat, radial_segs=48, parent=mp_grp)
    set_srt(t_seat, pos=(TOURB_POS[0], 0.0, TOURB_POS[1]))

    # 2. Interlocking Gear Train (Y = 0.34..0.60 cm)
    gears_grp = ensure_group("GearTrain_GRP", grp)

    # Mainspring Barrel at 12 o'clock (0, -0.82): coiled mainspring bands + lower drum gear + upper ratchet wheel
    barrel_grp = ensure_group("Mainspring_Barrel_GRP", gears_grp)
    # Open-worked drum rim & coiled dark-blued mainspring ribbons inside (Y = 0.30..0.44)
    for bi, br in enumerate((0.22, 0.30, 0.38, 0.46, 0.53)):
        spring_prof = ((br - 0.014, 0.31), (br, 0.31), (br, 0.43), (br - 0.014, 0.43))
        sp_m = create_revolved_profile(f"Mainspring_Coil_{bi:02d}_M_BluedSteel_GEO", spring_prof, radial_segs=40, parent=barrel_grp)
        set_srt(sp_m, pos=(BARREL_POS[0], 0.0, BARREL_POS[1]))

    # Barrel Gear (48 teeth, r=0.62, Y=0.38) meshing with Center Pinion (16 teeth, r=0.20, Y=0.38)
    rot_barrel = 0.0
    create_gear(
        "Mainspring_BarrelWheel",
        radius=0.62,
        teeth=48,
        thickness=0.065,
        spokes=5,
        hole_r=0.10,
        mat_tag="SteelBrushed",
        parent=barrel_grp,
        center=(BARREL_POS[0], 0.38, BARREL_POS[1]),
        rot_y=rot_barrel,
    )
    rot_cpin = meshed_rotation_y(BARREL_POS, CENTER_POS, 48, rot_barrel, 16)
    create_gear(
        "Center_PinionGear",
        radius=0.20,
        teeth=16,
        thickness=0.065,
        spokes=0,
        hole_r=0.055,
        mat_tag="SteelPolished",
        parent=gears_grp,
        center=(CENTER_POS[0], 0.38, CENTER_POS[1]),
        rot_y=rot_cpin,
    )

    # Upper Ratchet Wheel on barrel (Y = 0.585, spoked steel, clear of Center Wheel at Y=0.50)
    create_gear(
        "Mainspring_RatchetWheel",
        radius=0.58,
        teeth=48,
        thickness=0.055,
        spokes=6,
        hole_r=0.10,
        mat_tag="SteelPolished",
        parent=barrel_grp,
        center=(BARREL_POS[0], 0.585, BARREL_POS[1]),
        rot_y=3.75,
    )

    # Center Wheel (0, 0), r = 0.50, 40 teeth, warm brass at Y = 0.50 cm
    rot_center = 0.0
    create_gear(
        "Center_Wheel",
        radius=0.50,
        teeth=40,
        thickness=0.060,
        spokes=5,
        hole_r=0.08,
        mat_tag="Brass",
        parent=gears_grp,
        center=(CENTER_POS[0], 0.50, CENTER_POS[1]),
        rot_y=rot_center,
    )

    # Third Wheel (2:30 o'clock), r = 0.36, 30 teeth, brushed steel at Y = 0.50 cm (meshes directly with Center Wheel!)
    rot_third = meshed_rotation_y(CENTER_POS, THIRD_POS, 40, rot_center, 30)
    create_gear(
        "Third_Wheel",
        radius=0.36,
        teeth=30,
        thickness=0.058,
        spokes=5,
        hole_r=0.07,
        mat_tag="SteelBrushed",
        parent=gears_grp,
        center=(THIRD_POS[0], 0.50, THIRD_POS[1]),
        rot_y=rot_third,
    )

    # Fourth Wheel (8:30 o'clock), r = 0.30, 26 teeth, brass at Y = 0.50 cm (meshes directly with Center Wheel!)
    rot_fourth = meshed_rotation_y(CENTER_POS, FOURTH_POS, 40, rot_center, 26)
    create_gear(
        "Fourth_Wheel",
        radius=0.30,
        teeth=26,
        thickness=0.058,
        spokes=5,
        hole_r=0.065,
        mat_tag="Brass",
        parent=gears_grp,
        center=(FOURTH_POS[0], 0.50, FOURTH_POS[1]),
        rot_y=rot_fourth,
    )

    # Fifth / Intermediate Wheel (10:15 o'clock), r = 0.24, 22 teeth, brushed steel at Y = 0.50 cm (meshes with Fourth!)
    rot_fifth = meshed_rotation_y(FOURTH_POS, FIFTH_POS, 26, rot_fourth, 22)
    create_gear(
        "Fifth_Wheel",
        radius=0.24,
        teeth=22,
        thickness=0.055,
        spokes=4,
        hole_r=0.055,
        mat_tag="SteelBrushed",
        parent=gears_grp,
        center=(FIFTH_POS[0], 0.50, FIFTH_POS[1]),
        rot_y=rot_fifth,
    )

    # Crown Winding Coupling Wheel (3 o'clock), r = 0.24, 22 teeth, brass at Y = 0.50 cm (meshes with Third!)
    rot_wind = meshed_rotation_y(THIRD_POS, WIND_POS, 30, rot_third, 22)
    create_gear(
        "Winding_Wheel",
        radius=0.24,
        teeth=22,
        thickness=0.055,
        spokes=4,
        hole_r=0.055,
        mat_tag="Brass",
        parent=gears_grp,
        center=(WIND_POS[0], 0.50, WIND_POS[1]),
        rot_y=rot_wind,
    )
    # Winding clutch pinion coupling crown stem to Winding_Wheel
    poly_cyl("Crown_InternalStem_M_SteelPolished_GEO", (1.76, 0.46, 0.0), 0.048, 0.62, parent=gears_grp, sx=16, rot=(0.0, 0.0, 90.0), bevel=0.005, segments=2)

    # Pinions & Arbors connecting each gear shaft cleanly from mainplate up to bridge chatons
    for aname, (ax, az), ar, y_bot, y_top in (
        ("Barrel", BARREL_POS, 0.068, 0.22, 0.72),
        ("Center", CENTER_POS, 0.055, 0.22, 0.91),
        ("Third", THIRD_POS, 0.048, 0.22, 0.72),
        ("Fourth", FOURTH_POS, 0.045, 0.22, 0.72),
        ("Fifth", FIFTH_POS, 0.040, 0.22, 0.72),
        ("Winding", WIND_POS, 0.040, 0.22, 0.72),
        ("Tourbillon", TOURB_POS, 0.052, 0.22, 0.70),
    ):
        poly_cyl(f"Arbor_{aname}_M_SteelPolished_GEO", (ax, 0.5 * (y_bot + y_top), az), ar, y_top - y_bot, parent=gears_grp, sx=16, bevel=0.005, segments=2)

    # 3. 6 o'clock Flying Tourbillon Cage (Z = +0.86 cm, Y = 0.36..0.68 cm)
    tourb_grp = ensure_group("Tourbillon_GRP", grp)
    # Lower fixed escape wheel (Y = 0.36)
    create_gear(
        "Tourbillon_EscapeWheel",
        radius=0.45,
        teeth=36,
        thickness=0.042,
        spokes=6,
        hole_r=0.07,
        mat_tag="SteelBrushed",
        parent=tourb_grp,
        center=(TOURB_POS[0], 0.36, TOURB_POS[1]),
    )

    # Balance Wheel (radius = 0.44 cm, Y = 0.48 cm, warm brass rim + 3 curved-style beveled spokes + 12 timing screws)
    bal_prof = ((0.375, 0.44), (TOURB_BALANCE_R, 0.44), (TOURB_BALANCE_R, 0.52), (0.375, 0.52))
    bal_rim = create_revolved_profile("Tourbillon_BalanceRim_M_Brass_GEO", bal_prof, radial_segs=56, parent=tourb_grp)
    set_srt(bal_rim, pos=(TOURB_POS[0], 0.0, TOURB_POS[1]))
    poly_cyl("Tourbillon_BalanceHub_M_Brass_GEO", (TOURB_POS[0], 0.48, TOURB_POS[1]), 0.085, 0.075, parent=tourb_grp, sx=20, bevel=0.006, segments=2)
    for si in range(3):
        ang_d = si * 120.0 + 30.0
        ang_r = math.radians(ang_d)
        poly_box(
            f"Tourbillon_BalSpoke_{si:02d}_M_Brass_GEO",
            (TOURB_POS[0] + 0.23 * math.cos(ang_r), 0.48, TOURB_POS[1] + 0.23 * math.sin(ang_r)),
            (0.32, 0.040, 0.045),
            parent=tourb_grp,
            rot=(0.0, -ang_d, 0.0),
            bevel=0.006,
            segments=2,
        )
    # 12 Micro-Timing Screws around balance wheel perimeter
    bal_screw_tmpl = ensure_group("BalanceTimingScrew_TMPL", tmpl_grp)
    cmds.setAttr(f"{bal_screw_tmpl}.visibility", 0)
    poly_cyl("BalTimingScrew_M_SteelPolished_GEO", (0.0, 0.0, 0.0), 0.018, 0.036, parent=bal_screw_tmpl, sx=12, rot=(0.0, 0.0, 90.0), bevel=0.004, segments=2)
    for bi in range(12):
        ang_d = bi * 30.0
        ang_r = math.radians(ang_d)
        instance_template(
            bal_screw_tmpl,
            f"Tourb_TimingScrew_{bi:02d}_INST",
            tourb_grp,
            pos=(TOURB_POS[0] + 0.452 * math.cos(ang_r), 0.48, TOURB_POS[1] + 0.452 * math.sin(ang_r)),
            rot=(0.0, -ang_d, 0.0),
        )

    # Procedural 6-coil Coiled Hairspring (Y = 0.56 cm)
    _build_spiral_hairspring(tourb_grp, (TOURB_POS[0], 0.56, TOURB_POS[1]))

    # 3-Arm Skeletonized Tourbillon Cage Bridge (radius = 0.52 cm, Y = 0.62..0.68 cm, brushed steel)
    cage_ring_prof = ((0.46, 0.60), (TOURB_CAGE_R, 0.60), (TOURB_CAGE_R, 0.66), (0.46, 0.66))
    cage_ring = create_revolved_profile("Tourbillon_CageOuterRing_M_SteelBrushed_GEO", cage_ring_prof, radial_segs=48, parent=tourb_grp)
    set_srt(cage_ring, pos=(TOURB_POS[0], 0.0, TOURB_POS[1]))
    poly_cyl("Tourbillon_CageCenterCap_M_SteelBrushed_GEO", (TOURB_POS[0], 0.64, TOURB_POS[1]), 0.125, 0.055, parent=tourb_grp, sx=24, bevel=0.008, segments=2)
    for ci in range(3):
        ang_d = ci * 120.0 - 90.0
        ang_r = math.radians(ang_d)
        poly_box(
            f"Tourbillon_CageArm_{ci:02d}_M_SteelBrushed_GEO",
            (TOURB_POS[0] + 0.29 * math.cos(ang_r), 0.64, TOURB_POS[1] + 0.29 * math.sin(ang_r)),
            (0.41, 0.048, 0.072),
            parent=tourb_grp,
            rot=(0.0, -ang_d, 0.0),
            bevel=0.009,
            segments=2,
        )

    # 4. 3 Sculpted Open-Worked Bridges (Y = 0.65..0.72 cm, Mat_Steel_Brushed)
    bridges_grp = ensure_group("Bridges_GRP", grp)

    # Bridge 1: Upper Mainspring Barrel & Fifth Wheel Sweeping Bridge
    b1_prof = (
        (-1.46, -0.58), (-1.18, -0.96), (-0.42, -1.24), (0.46, -1.22),
        (0.76, -0.82), (0.28, -0.66), (-0.34, -0.70), (-0.82, -0.32),
        (-1.12, -0.14), (-1.34, -0.32),
    )
    create_prism_y("Bridge_Mainspring_M_SteelBrushed_GEO", b1_prof, 0.64, 0.71, parent=bridges_grp, bevel=0.012, segments=2)

    # Bridge 2: Train Gear Sweeping Y-Bridge (spanning Center, Third/Winding & Fourth wheel pivots)
    b2_prof = (
        (-1.26, -0.22), (-0.90, -0.34), (-0.22, -0.18), (0.22, -0.18),
        (0.96, -0.28), (1.58, -0.06), (1.58, 0.16), (0.94, 0.04),
        (0.24, 0.18), (-0.22, 0.16), (-0.84, -0.06), (-1.18, -0.02),
    )
    create_prism_y("Bridge_GearTrain_M_SteelBrushed_GEO", b2_prof, 0.64, 0.71, parent=bridges_grp, bevel=0.012, segments=2)

    # Bridge 3: Lower Tourbillon Framing C-Cock Bridge (framing Tourbillon at Z = +0.86 without blocking cage)
    b3_prof = (
        (-1.38, 0.78), (-0.78, 1.30), (-0.30, 1.48), (0.30, 1.48),
        (0.78, 1.30), (1.38, 0.78), (1.16, 0.62), (0.64, 1.08),
        (0.24, 1.24), (-0.24, 1.24), (-0.64, 1.08), (-1.16, 0.62),
    )
    create_prism_y("Bridge_TourbillonArch_M_SteelBrushed_GEO", b3_prof, 0.63, 0.70, parent=bridges_grp, bevel=0.012, segments=2)

    # 5. 10 Ruby Jewel Bearings in Gold Chatons (Mat_Ruby_Jewel + Mat_Brass_Gears)
    chaton_tmpl = _build_ruby_chaton_template(tmpl_grp)
    jewels_grp = ensure_group("RubyChatons_GRP", grp)
    jewel_coords = (
        (BARREL_POS[0], 0.705, BARREL_POS[1]),
        (CENTER_POS[0], 0.705, CENTER_POS[1]),
        (THIRD_POS[0], 0.705, THIRD_POS[1]),
        (FOURTH_POS[0], 0.705, FOURTH_POS[1]),
        (FIFTH_POS[0], 0.705, FIFTH_POS[1]),
        (WIND_POS[0], 0.705, WIND_POS[1]),
        (TOURB_POS[0], 0.665, TOURB_POS[1]),     # Center upper tourbillon jewel
        (0.0, 0.275, 0.86),                       # Lower tourbillon base jewel
        (-0.52, 0.705, -0.96),                    # Barrel auxiliary jewel
        (0.46, 0.695, 1.24),                      # Escapement pallet jewel
    )
    for ji, jpos in enumerate(jewel_coords):
        instance_template(chaton_tmpl, f"RubyChaton_{ji:02d}_INST", jewels_grp, pos=jpos)

    # 6. 16 Blued-Steel Slotted Micro-Screws across Bridges & Mainplate
    screw_tmpl = _build_micro_screw_template(tmpl_grp)
    screws_grp = ensure_group("BluedMicroScrews_GRP", grp)
    screw_coords = (
        (-1.26, 0.705, -0.58), (-0.42, 0.705, -1.08), (0.38, 0.705, -1.06), (0.60, 0.705, -0.78),
        (-1.08, 0.705, -0.14), (-0.48, 0.705, -0.14), (0.58, 0.705, -0.10), (1.42, 0.705, 0.04),
        (-1.18, 0.695, 0.76), (-0.56, 0.695, 1.18), (0.0, 0.695, 1.36), (0.56, 0.695, 1.18),
        (1.18, 0.695, 0.76), (TOURB_POS[0], 0.655, TOURB_POS[1] - 0.48),
        (TOURB_POS[0] + 0.42, 0.655, TOURB_POS[1] + 0.24),
        (TOURB_POS[0] - 0.42, 0.655, TOURB_POS[1] + 0.24),
    )
    for si, spos in enumerate(screw_coords):
        instance_template(screw_tmpl, f"BluedScrew_{si:02d}_INST", screws_grp, pos=spos, rot=(0.0, si * 37.0, 0.0))

    log("[Part B] Built Skeleton Mainplate, Interlocking Gear Train, 6-Coil Tourbillon, 3 Bridges, 10 Ruby Chatons & 16 Slotted Screws.")
    return grp


# ===========================================================================
# 7. PART C: CHAPTER RING, INDICES, DAUPHINE HANDS & SAPPHIRE CRYSTAL
# ===========================================================================


def _build_dauphine_hand(name: str, length: float, tail_len: float, max_w: float, y_base: float, ridge_h: float, mat_tag: str, parent: str, yaw_deg: float) -> str:
    """Create a sharp two-faceted diamond-profile Dauphine watch hand pointing along -Z (rotated by yaw_deg)."""
    # Local coords: +Z is tail, -Z is tip (-length)
    hw = max_w * 0.5
    shoulder_z = -length * 0.14
    verts = (
        (0.0, y_base, tail_len),                    # 0: tail back bottom
        (-hw * 0.55, y_base + ridge_h * 0.3, tail_len * 0.4),  # 1: left tail
        (hw * 0.55, y_base + ridge_h * 0.3, tail_len * 0.4),   # 2: right tail
        (-hw, y_base, shoulder_z),                  # 3: left widest shoulder
        (hw, y_base, shoulder_z),                   # 4: right widest shoulder
        (0.0, y_base + ridge_h, 0.0),               # 5: central apex ridge at arbor
        (0.0, y_base + ridge_h * 0.85, shoulder_z), # 6: central ridge at shoulder
        (0.0, y_base + 0.004, -length),             # 7: needle tip
        (0.0, y_base - 0.004, shoulder_z),          # 8: underside spine at shoulder
        (0.0, y_base - 0.004, 0.0),                 # 9: underside spine at arbor
    )
    faces = (
        # Top left & right beveled facets from shoulder to needle tip
        (3, 7, 6), (6, 7, 4),
        # Top left & right beveled facets from arbor to shoulder
        (1, 3, 6, 5), (5, 6, 4, 2),
        # Tail cap facets
        (0, 1, 5, 2),
        # Underside facets
        (3, 8, 7), (7, 8, 4),
        (1, 9, 8, 3), (2, 4, 8, 9),
        (0, 2, 9, 1),
    )
    hand = create_mesh_openmaya(f"{name}_M_{mat_tag}_GEO", verts, faces, parent=parent, soft_angle=18.0)
    set_srt(hand, rot=(0.0, yaw_deg, 0.0))
    return hand


def build_dial_and_crystal(watch_grp: str, tmpl_grp: str) -> str:
    """Build sloped chapter ring, 60 minute ticks, 12 baton indices, Dauphine hands & domed sapphire crystal."""
    grp = ensure_group("Dial_GRP", watch_grp)

    # 1. Sloped Dark Gunmetal Chapter Ring (r = 1.60..1.78 cm, Y = 0.72..0.82 cm)
    chap_prof = (
        (1.60, 0.71),
        (1.78, 0.71),
        (1.78, 0.82),
        (1.60, 0.74),
    )
    create_revolved_profile("Dial_ChapterRing_M_DarkMainplate_GEO", chap_prof, radial_segs=72, parent=grp, soft_angle=35.0)

    # 2. 60 Crisp Silver Radial Minute Tick Marks + 12 Applied Faceted Baton Hour Indices
    tick_tmpl = ensure_group("MinuteTick_TMPL", tmpl_grp)
    cmds.setAttr(f"{tick_tmpl}.visibility", 0)
    poly_box("MinuteTick_Bar_M_SteelPolished_GEO", (0.0, 0.0, 0.0), (0.014, 0.012, 0.075), parent=tick_tmpl, rot=(-24.0, 0.0, 0.0), bevel=0.003, segments=2)

    baton_tmpl = ensure_group("HourBaton_TMPL", tmpl_grp)
    cmds.setAttr(f"{baton_tmpl}.visibility", 0)
    poly_box("HourBaton_Body_M_SteelPolished_GEO", (0.0, 0.0, 0.0), (0.056, 0.026, 0.165), parent=baton_tmpl, rot=(-24.0, 0.0, 0.0), bevel=0.008, segments=2)

    ticks_grp = ensure_group("ChapterTicks_GRP", grp)
    for mi in range(60):
        ang_deg = mi * 6.0
        ang_r = math.radians(ang_deg)
        rt = 1.725
        # rotY maps local -Z outward/inward radially around clock face
        instance_template(
            tick_tmpl,
            f"MinuteTick_{mi:02d}_INST",
            ticks_grp,
            pos=(rt * math.sin(ang_r), 0.798, -rt * math.cos(ang_r)),
            rot=(0.0, -ang_deg, 0.0),
        )

    for hi in range(12):
        ang_deg = hi * 30.0
        ang_r = math.radians(ang_deg)
        rb = 1.66
        if hi == 0:
            # Double-baton marker at 12 o'clock
            for off_x, tag in ((-0.042, "A"), (0.042, "B")):
                instance_template(
                    baton_tmpl,
                    f"HourBaton_12_{tag}_INST",
                    ticks_grp,
                    pos=(off_x, 0.772, -rb),
                    rot=(0.0, 0.0, 0.0),
                )
        else:
            instance_template(
                baton_tmpl,
                f"HourBaton_{hi:02d}_INST",
                ticks_grp,
                pos=(rb * math.sin(ang_r), 0.772, -rb * math.cos(ang_r)),
                rot=(0.0, -ang_deg, 0.0),
            )

    # 3. Faceted Dauphine Hands (10:10 iconic pose) + Blued-Steel Seconds Pointer + Center Cap
    hands_grp = ensure_group("Hands_GRP", grp)
    # 10 o'clock hour hand (+55 deg CCW from 12 o'clock -> yaw = +55 deg)
    _build_dauphine_hand("Hand_Hour", 1.05, 0.24, 0.14, 0.84, 0.022, "SteelPolished", hands_grp, yaw_deg=55.0)
    # 10 minutes / 2 o'clock minute hand (-60 deg CW from 12 o'clock -> yaw = -60 deg)
    _build_dauphine_hand("Hand_Minute", 1.48, 0.28, 0.11, 0.875, 0.022, "SteelPolished", hands_grp, yaw_deg=-60.0)
    # Slim blued-steel seconds pointer (~4:20 -> yaw = -130 deg)
    _build_dauphine_hand("Hand_Seconds", 1.56, 0.36, 0.042, 0.905, 0.012, "BluedSteel", hands_grp, yaw_deg=-130.0)
    # Stacked central hand arbor cap
    poly_cyl("Hands_CenterCap_M_SteelPolished_GEO", (0.0, 0.918, 0.0), 0.082, 0.032, parent=hands_grp, sx=24, bevel=0.008, segments=2)

    # 4. Domed Sapphire Crystal (Y = 0.95..1.15 cm, r = 1.79 cm, Mat_Sapphire_Glass, aiOpaque=0)
    crys_segs = 64
    # Thin double-walled convex meniscus shell (0.025 cm thick) for realistic sapphire refraction!
    crys_prof: list[tuple[float, float]] = []
    n_arc = 10
    r_edge = 1.79
    y_edge = 0.95
    dome_rise = CRYSTAL_APEX_Y - y_edge  # 0.20 cm -> apex at exact Y = 1.15 cm!
    # Outer top surface from edge to near pole
    for i in range(n_arc + 1):
        t = i / float(n_arc)
        rr = max(0.015, r_edge * math.cos(t * math.pi * 0.5))
        yy = y_edge + dome_rise * math.sin(t * math.pi * 0.5)
        crys_prof.append((rr, yy))
    # Inner bottom surface back from near pole to edge (0.025 cm thinner)
    for i in range(n_arc, -1, -1):
        t = i / float(n_arc)
        rr = max(0.015, (r_edge - 0.022) * math.cos(t * math.pi * 0.5))
        yy = (y_edge - 0.020) + (dome_rise - 0.005) * math.sin(t * math.pi * 0.5)
        crys_prof.append((rr, yy))
    create_revolved_profile("Crystal_SapphireDome_M_Sapphire_GEO", crys_prof, radial_segs=crys_segs, parent=grp, soft_angle=70.0)

    log("[Part C] Built Sloped Chapter Ring, 60 Ticks, 12 Baton Indices, Dauphine Hands & Domed Sapphire Crystal.")
    return grp


# ===========================================================================
# 8. PART D: MINIMALIST DARK SLATE DISPLAY PLINTH (Plinth_GRP)
# ===========================================================================


def build_display_plinth(geo_grp: str, watch_grp: str) -> str:
    """Tilt Watch_Assembly_GRP 28 deg and seat it cleanly onto a chamfered dark slate plinth at Y=0."""
    # Tilt watch by exact rotateX = 28 deg first so we can measure world contact bounds cleanly!
    set_srt(watch_grp, pos=(0.0, 0.0, 0.0), rot=(WATCH_TILT_X_DEG, 0.0, 0.0))
    wbb = cmds.exactWorldBoundingBox(watch_grp)
    # Place watch so 6 o'clock lower lug tips sit cleanly at Y = 1.24 cm (resting inside slate cradle)
    cradle_seat_y = PLINTH_H + 0.04  # 1.24 cm
    watch_y_offset = cradle_seat_y - wbb[1]
    set_srt(watch_grp, pos=(0.0, watch_y_offset, 0.0), rot=(WATCH_TILT_X_DEG, 0.0, 0.0))

    plinth_grp = ensure_group("Plinth_GRP", geo_grp)

    # 1. Main Chamfered Dark Slate Pedestal (10.0 x 1.2 x 10.0 cm, grounded at exact Y = 0.0)
    poly_box(
        "Plinth_BaseBlock_M_Slate_GEO",
        (0.0, PLINTH_H * 0.5, 0.0),
        (PLINTH_W, PLINTH_H, PLINTH_D),
        parent=plinth_grp,
        bevel=0.065,
        segments=2,
    )

    # 2. Recessed Watch Cradle Saddle & Angled Caseback Support Rest
    # Lower front cradle rest pad under 6 o'clock lugs + subtle front stop lip hugging lug tips
    lug_bb = cmds.exactWorldBoundingBox("Lug_06_L_INST")
    tilt_r = math.radians(WATCH_TILT_X_DEG)
    lug_z_world = 2.34 * math.cos(tilt_r)
    # Flush support pad directly under the 6 o'clock lug bottoms (Y = 1.20..1.25 cm)
    poly_box(
        "Plinth_FrontCradlePad_M_Slate_GEO",
        (0.0, PLINTH_H + 0.02, lug_z_world - 0.05),
        (2.80, 0.06, 0.46),
        parent=plinth_grp,
        bevel=0.015,
        segments=2,
    )
    # Front stop lip nestled flush against the front lug tips
    poly_box(
        "Plinth_FrontCradleStop_M_Slate_GEO",
        (0.0, PLINTH_H + 0.09, lug_bb[5] + 0.09),
        (2.80, 0.20, 0.18),
        parent=plinth_grp,
        bevel=0.020,
        segments=2,
    )

    # Sloped 28-deg Rear Support Rest rising from Y = 1.20 cm flush up against the tilted caseback (local y = 0.0)
    # In tilted watch coords, local (0, 0, z_loc) maps to:
    #   Y_w = watch_y_offset - z_loc * sin(28), Z_w = z_loc * cos(28)
    # Support the upper half of the caseback cleanly (z_loc from -0.25 to -1.75) without blocking center view!
    z_a, z_b = -0.15, -1.65
    ya = watch_y_offset - z_a * math.sin(tilt_r)
    za = z_a * math.cos(tilt_r)
    yb = watch_y_offset - z_b * math.sin(tilt_r)
    zb = z_b * math.cos(tilt_r)

    # Build twin carved slate cradle cheeks supporting the caseback outer ring cleanly (X = +-1.15 cm)
    backrest_profile_yz = (
        (zb - 0.15, PLINTH_H - 0.02),
        (za + 0.10, PLINTH_H - 0.02),
        (za, ya + 0.01),
        (zb, yb + 0.01),
    )
    # Extrude backrest saddle profile along X using create_mesh_openmaya
    for side, cx, hw in (("L", -1.10, 0.28), ("R", 1.10, 0.28)):
        verts = []
        for z_p, y_p in backrest_profile_yz:
            verts.append((cx - hw, y_p, z_p))
        for z_p, y_p in backrest_profile_yz:
            verts.append((cx + hw, y_p, z_p))
        faces = [
            [0, 1, 2, 3],
            [7, 6, 5, 4],
            [0, 4, 5, 1],
            [1, 5, 6, 2],
            [2, 6, 7, 3],
            [3, 7, 4, 0],
        ]
        create_mesh_openmaya(
            f"Plinth_BackSupport_{side}_M_Slate_GEO",
            verts,
            faces,
            parent=plinth_grp,
            bevel=0.015,
            segments=2,
            soft_angle=30.0,
        )

    # Subtle recessed nameplate/groove trim on front edge of slate pedestal
    poly_box(
        "Plinth_FrontGrooveBar_M_Slate_GEO",
        (0.0, PLINTH_H + 0.01, 3.65),
        (4.40, 0.04, 0.18),
        parent=plinth_grp,
        bevel=0.008,
        segments=2,
    )

    log(f"[Part D] Tilted Watch_Assembly_GRP rotateX={WATCH_TILT_X_DEG} deg, Y={watch_y_offset:.3f} cm, seated on Slate Plinth.")
    return plinth_grp


# ===========================================================================
# 9. UV-FREE PROCEDURAL ARNOLD PBR SHADERS (Section 5)
# ===========================================================================


def _create_shader_and_sg(mat_name: str, sg_name: str) -> tuple[str, str]:
    for n in (sg_name, mat_name):
        if cmds.objExists(n):
            cmds.delete(n)
    mat = cmds.shadingNode("aiStandardSurface", asShader=True, name=mat_name)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=sg_name)
    cmds.connectAttr(f"{mat}.outColor", f"{sg}.surfaceShader", force=True)
    return mat, sg


def _world_noise(
    name: str,
    scale: tuple[float, float, float],
    octaves: int = 4,
    distortion: float = 0.35,
    color1: tuple[float, float, float] = (0.0, 0.0, 0.0),
    color2: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> str:
    n = cmds.shadingNode("aiNoise", asTexture=True, name=name)
    safe_set_attr(n, "coordSpace", 0)  # World space
    safe_set_attr(n, "octaves", octaves)
    safe_set_attr(n, "distortion", distortion)
    safe_set_attr(n, "scale", scale[0], scale[1], scale[2], type="double3")
    safe_set_attr(n, "color1", color1[0], color1[1], color1[2], type="double3")
    safe_set_attr(n, "color2", color2[0], color2[1], color2[2], type="double3")
    return n


def _remap(name: str, plug: str, out_min: float, out_max: float) -> str:
    rv = cmds.shadingNode("remapValue", asUtility=True, name=name)
    safe_set_attr(rv, "inputMin", 0.0)
    safe_set_attr(rv, "inputMax", 1.0)
    safe_set_attr(rv, "outputMin", out_min)
    safe_set_attr(rv, "outputMax", out_max)
    cmds.connectAttr(plug, f"{rv}.inputValue", force=True)
    return rv


def _ao_multiply(prefix: str, color_plug: str, far_clip: float = 0.6, dark: float = 0.55) -> str:
    ao = cmds.shadingNode("aiAmbientOcclusion", asShader=True, name=f"{prefix}_AO")
    safe_set_attr(ao, "samples", 4)
    safe_set_attr(ao, "spread", 0.85)
    safe_set_attr(ao, "farClip", far_clip)
    safe_set_attr(ao, "white", 1.0, 1.0, 1.0, type="double3")
    safe_set_attr(ao, "black", dark, dark, dark, type="double3")
    mult = cmds.shadingNode("aiMultiply", asUtility=True, name=f"{prefix}_AOMult")
    cmds.connectAttr(color_plug, f"{mult}.input1", force=True)
    cmds.connectAttr(f"{ao}.outColor", f"{mult}.input2", force=True)
    return f"{mult}.outColor"


def _attach_bump(mat: str, plug: str, height: float, name: str) -> str:
    bmp = cmds.shadingNode("aiBump2d", asUtility=True, name=name)
    safe_set_attr(bmp, "bumpHeight", height)
    cmds.connectAttr(plug, f"{bmp}.bumpMap", force=True)
    cmds.connectAttr(f"{bmp}.outValue", f"{mat}.normalCamera", force=True)
    return bmp


def build_materials() -> dict[str, str]:
    """Build all 8 UV-free procedural Arnold PBR shading groups specified in Section 5."""
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.colorManagementPrefs(edit=True, cmEnabled=True)
    try:
        cmds.colorManagementPrefs(edit=True, renderingSpaceName="ACEScg")
        cmds.colorManagementPrefs(edit=True, viewTransformName="ACES 1.0 SDR-video (sRGB)")
    except RuntimeError:
        pass

    # 1. Mat_Steel_Brushed: baseColor=(0.68,0.70,0.73), metalness=1.0, rough=0.22..0.32, aniso=0.55
    m_sb, sg_sb = _create_shader_and_sg("Mat_Steel_Brushed", "SG_Steel_Brushed")
    c_sb1 = srgb_to_acescg(0.62, 0.64, 0.67)
    c_sb2 = srgb_to_acescg(0.68, 0.70, 0.73)
    n_sb = _world_noise("SteelBrushed_Noise", (18.0, 24.0, 12.0), octaves=4, distortion=0.15, color1=c_sb1, color2=c_sb2)
    cmds.connectAttr(_ao_multiply("SteelBrushed", f"{n_sb}.outColor", far_clip=0.6, dark=0.58), f"{m_sb}.baseColor", force=True)
    cmds.connectAttr(f"{_remap('SteelBrushed_Rough', f'{n_sb}.outColorR', 0.22, 0.32)}.outValue", f"{m_sb}.specularRoughness", force=True)
    safe_set_attr(m_sb, "base", 1.0)
    safe_set_attr(m_sb, "metalness", 1.0)
    safe_set_attr(m_sb, "specular", 1.0)
    safe_set_attr(m_sb, "specularAnisotropy", 0.55)
    _attach_bump(m_sb, f"{n_sb}.outColorR", 0.002, "SteelBrushed_Bump")

    # 2. Mat_Steel_Polished: baseColor=(0.85,0.87,0.90), metalness=1.0, rough=0.05
    m_sp, sg_sp = _create_shader_and_sg("Mat_Steel_Polished", "SG_Steel_Polished")
    c_sp1 = srgb_to_acescg(0.82, 0.84, 0.87)
    c_sp2 = srgb_to_acescg(0.85, 0.87, 0.90)
    n_sp = _world_noise("SteelPolished_Noise", (22.0, 22.0, 22.0), octaves=3, distortion=0.1, color1=c_sp1, color2=c_sp2)
    cmds.connectAttr(_ao_multiply("SteelPolished", f"{n_sp}.outColor", far_clip=0.6, dark=0.68), f"{m_sp}.baseColor", force=True)
    safe_set_attr(m_sp, "base", 1.0)
    safe_set_attr(m_sp, "metalness", 1.0)
    safe_set_attr(m_sp, "specular", 1.0)
    safe_set_attr(m_sp, "specularRoughness", 0.05)

    # 3. Mat_Brass_Gears: baseColor=(0.86,0.66,0.30), metalness=1.0, rough=0.18..0.26
    m_bg, sg_bg = _create_shader_and_sg("Mat_Brass_Gears", "SG_Brass_Gears")
    c_bg1 = srgb_to_acescg(0.76, 0.56, 0.24)
    c_bg2 = srgb_to_acescg(0.86, 0.66, 0.30)
    n_bg = _world_noise("BrassGears_Noise", (20.0, 20.0, 20.0), octaves=4, distortion=0.2, color1=c_bg1, color2=c_bg2)
    cmds.connectAttr(_ao_multiply("BrassGears", f"{n_bg}.outColor", far_clip=0.6, dark=0.52), f"{m_bg}.baseColor", force=True)
    cmds.connectAttr(f"{_remap('BrassGears_Rough', f'{n_bg}.outColorR', 0.18, 0.26)}.outValue", f"{m_bg}.specularRoughness", force=True)
    safe_set_attr(m_bg, "base", 1.0)
    safe_set_attr(m_bg, "metalness", 1.0)
    safe_set_attr(m_bg, "specular", 1.0)
    _attach_bump(m_bg, f"{n_bg}.outColorR", 0.002, "BrassGears_Bump")

    # 4. Mat_Blued_Steel: baseColor=(0.06,0.16,0.58), metalness=0.95, rough=0.12
    m_bs, sg_bs = _create_shader_and_sg("Mat_Blued_Steel", "SG_Blued_Steel")
    c_bs1 = srgb_to_acescg(0.04, 0.12, 0.48)
    c_bs2 = srgb_to_acescg(0.06, 0.16, 0.58)
    n_bs = _world_noise("BluedSteel_Noise", (16.0, 16.0, 16.0), octaves=3, distortion=0.15, color1=c_bs1, color2=c_bs2)
    cmds.connectAttr(_ao_multiply("BluedSteel", f"{n_bs}.outColor", far_clip=0.6, dark=0.58), f"{m_bs}.baseColor", force=True)
    safe_set_attr(m_bs, "base", 1.0)
    safe_set_attr(m_bs, "metalness", 0.95)
    safe_set_attr(m_bs, "specular", 1.0)
    safe_set_attr(m_bs, "specularRoughness", 0.12)

    # 5. Mat_Ruby_Jewel: baseColor=(0.75,0.03,0.14), trans=0.85, transCol=(0.90,0.05,0.22), IOR=1.77, rough=0.04
    m_rj, sg_rj = _create_shader_and_sg("Mat_Ruby_Jewel", "SG_Ruby_Jewel")
    c_rb = srgb_to_acescg(0.75, 0.03, 0.14)
    c_rt = srgb_to_acescg(0.90, 0.05, 0.22)
    safe_set_attr(m_rj, "base", 0.15)
    safe_set_attr(m_rj, "baseColor", c_rb[0], c_rb[1], c_rb[2], type="double3")
    safe_set_attr(m_rj, "transmission", 0.85)
    safe_set_attr(m_rj, "transmissionColor", c_rt[0], c_rt[1], c_rt[2], type="double3")
    safe_set_attr(m_rj, "transmissionDepth", 0.35)
    safe_set_attr(m_rj, "specular", 1.0)
    safe_set_attr(m_rj, "specularIOR", 1.77)
    safe_set_attr(m_rj, "specularRoughness", 0.04)

    # 6. Mat_Sapphire_Glass: base=0.0, trans=0.98, IOR=1.77, rough=0.01, coat=0.25, coatColor=(0.75,0.85,1.0)
    m_sg, sg_sg = _create_shader_and_sg("Mat_Sapphire_Glass", "SG_Sapphire_Glass")
    c_coat = srgb_to_acescg(0.75, 0.85, 1.0)
    safe_set_attr(m_sg, "base", 0.0)
    safe_set_attr(m_sg, "transmission", 0.98)
    safe_set_attr(m_sg, "specular", 1.0)
    safe_set_attr(m_sg, "specularIOR", 1.77)
    safe_set_attr(m_sg, "specularRoughness", 0.01)
    safe_set_attr(m_sg, "coat", 0.25)
    safe_set_attr(m_sg, "coatRoughness", 0.02)
    safe_set_attr(m_sg, "coatColor", c_coat[0], c_coat[1], c_coat[2], type="double3")

    # 7. Mat_Dark_Mainplate: baseColor=(0.14,0.15,0.17), metalness=0.85, rough=0.38
    m_dm, sg_dm = _create_shader_and_sg("Mat_Dark_Mainplate", "SG_Dark_Mainplate")
    c_dm1 = srgb_to_acescg(0.11, 0.12, 0.14)
    c_dm2 = srgb_to_acescg(0.14, 0.15, 0.17)
    n_dm = _world_noise("DarkMainplate_Noise", (24.0, 24.0, 24.0), octaves=4, distortion=0.25, color1=c_dm1, color2=c_dm2)
    cmds.connectAttr(_ao_multiply("DarkMainplate", f"{n_dm}.outColor", far_clip=0.6, dark=0.45), f"{m_dm}.baseColor", force=True)
    safe_set_attr(m_dm, "base", 1.0)
    safe_set_attr(m_dm, "metalness", 0.85)
    safe_set_attr(m_dm, "specular", 0.85)
    safe_set_attr(m_dm, "specularRoughness", 0.38)
    _attach_bump(m_dm, f"{n_dm}.outColorR", 0.004, "DarkMainplate_Bump")

    # 8. Mat_Slate_Plinth: baseColor=(0.07,0.075,0.085), rough=0.68, fine aiBump2d
    m_sl, sg_sl = _create_shader_and_sg("Mat_Slate_Plinth", "SG_Slate_Plinth")
    c_sl1 = srgb_to_acescg(0.055, 0.060, 0.070)
    c_sl2 = srgb_to_acescg(0.07, 0.075, 0.085)
    n_sl = _world_noise("SlatePlinth_Noise", (14.0, 14.0, 14.0), octaves=5, distortion=0.45, color1=c_sl1, color2=c_sl2)
    cmds.connectAttr(_ao_multiply("SlatePlinth", f"{n_sl}.outColor", far_clip=0.6, dark=0.50), f"{m_sl}.baseColor", force=True)
    safe_set_attr(m_sl, "base", 1.0)
    safe_set_attr(m_sl, "specular", 0.35)
    safe_set_attr(m_sl, "specularRoughness", 0.68)
    _attach_bump(m_sl, f"{n_sl}.outColorR", 0.015, "SlatePlinth_Bump")

    lib = {
        "SteelBrushed": sg_sb,
        "SteelPolished": sg_sp,
        "Brass": sg_bg,
        "BluedSteel": sg_bs,
        "Ruby": sg_rj,
        "Sapphire": sg_sg,
        "DarkMainplate": sg_dm,
        "Slate": sg_sl,
    }
    log(f"[Materials] Built {len(lib)} UV-free procedural Arnold PBR shading groups.")
    return lib


def assign_materials_to_all_instances(root: str, lib: dict[str, str]) -> dict[str, int]:
    """Assign shaders across EVERY visible mesh instance path via cmds.ls(type='mesh', allPaths=True, long=True)."""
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
        cmds.sets(paths, edit=True, forceElement=sg)

    log(f"[Materials] Assigned PBR shaders across {count} visible mesh instance paths ({len(buckets)} SGs).")
    return {sg: len(paths) for sg, paths in buckets.items()}


# ===========================================================================
# 10. SELF-CHECK AUDIT (MODEL & SHADERS ONLY — ZERO LIGHTS/CAMERAS)
# ===========================================================================


def audit_watch(root: str = SCENE_ROOT) -> dict[str, object]:
    """Verify mesh count > 150, 0 on lambert1, aiOpaque==0 on sapphire crystal, zero lights/cameras."""
    errors: list[str] = []

    # 1. Hierarchy & zero orphans
    allowed = {"persp", "top", "front", "side", root}
    orphans = [t for t in (cmds.ls(assemblies=True) or []) if t not in allowed]
    if orphans:
        errors.append(f"Orphaned world assemblies: {orphans}")
    if not cmds.objExists(f"{root}|GEO_GRP"):
        errors.append(f"Missing required group: {root}|GEO_GRP")

    # 2. Zero lights, sky domes, extra cameras, or AOV/imager nodes
    light_types = ["light", "aiSkyDomeLight", "aiAreaLight", "aiMeshLight", "aiPhotometricLight"]
    found_lights = cmds.ls(type=light_types) or []
    if found_lights:
        errors.append(f"Unexpected lights found (model & shaders only!): {found_lights}")
    extra_cams = [c for c in (cmds.ls(type="camera") or []) if c not in {"perspShape", "topShape", "frontShape", "sideShape"}]
    if extra_cams:
        errors.append(f"Unexpected cameras found (model & shaders only!): {extra_cams}")

    # 3. Mesh count > 150 & zero meshes on lambert1
    all_meshes = cmds.ls(root, dag=True, allPaths=True, type="mesh", noIntermediate=True, long=True) or []
    visible_meshes = [m for m in all_meshes if "|TEMPLATES_GRP|" not in m]
    if len(visible_meshes) <= 150:
        errors.append(f"Visible mesh count {len(visible_meshes)} <= 150!")

    init_members = set(cmds.sets("initialShadingGroup", query=True) or [])
    on_lambert1 = [m for m in all_meshes if (m in init_members or m.split("|")[-1] in init_members)]
    if on_lambert1:
        errors.append(f"{len(on_lambert1)} meshes still on lambert1: {on_lambert1[:4]}")

    # 4. aiOpaque == 0 on Sapphire Crystal shape
    sapphire_shapes = [m for m in visible_meshes if "Crystal_SapphireDome" in m]
    if not sapphire_shapes:
        errors.append("Missing Sapphire Crystal mesh!")
    else:
        for shp in sapphire_shapes:
            if cmds.getAttr(f"{shp}.aiOpaque") != 0:
                errors.append(f"Sapphire crystal shape {shp} does not have aiOpaque=0!")

    # 5. UV NaN check across unique meshes
    nan_meshes = []
    seen_uids = set()
    for m in all_meshes:
        uid = cmds.ls(m, uuid=True)[0]
        if uid in seen_uids:
            continue
        seen_uids.add(uid)
        vals = cmds.polyEditUV(f"{m}.map[:]", query=True) or []
        if any(math.isnan(v) or math.isinf(v) for v in vals):
            nan_meshes.append(m)
    if nan_meshes:
        errors.append(f"Meshes with NaN UVs: {nan_meshes[:4]}")

    # 6. Grounding check: Plinth sits at Y = 0.0 and Watch rests cleanly on Plinth
    plinth_bb = cmds.exactWorldBoundingBox(f"{root}|GEO_GRP|Plinth_GRP")
    watch_bb = cmds.exactWorldBoundingBox(f"{root}|GEO_GRP|Watch_Assembly_GRP")
    if abs(plinth_bb[1] - 0.0) > 0.02:
        errors.append(f"Plinth minY={plinth_bb[1]:.4f} not grounded at Y=0.0")
    if watch_bb[1] < plinth_bb[1] or watch_bb[1] > 1.30:
        errors.append(f"Watch minY={watch_bb[1]:.4f} out of plinth cradle contact range [1.20..1.30]")

    report = {
        "errors": errors,
        "visible_mesh_count": len(visible_meshes),
        "total_mesh_paths": len(all_meshes),
        "on_lambert1_count": len(on_lambert1),
        "sapphire_aiOpaque": [cmds.getAttr(f"{s}.aiOpaque") for s in sapphire_shapes],
        "lights_count": len(found_lights),
        "extra_cameras_count": len(extra_cams),
        "plinth_bounds_cm": tuple(round(v, 3) for v in plinth_bb),
        "watch_bounds_cm": tuple(round(v, 3) for v in watch_bb),
    }

    print("=== LUXURY TOURBILLON WATCH AUDIT ===", flush=True)
    print(f"  Visible Meshes (>150)  : {report['visible_mesh_count']} (total paths: {report['total_mesh_paths']})", flush=True)
    print(f"  Meshes on lambert1     : {report['on_lambert1_count']}", flush=True)
    print(f"  Sapphire aiOpaque      : {report['sapphire_aiOpaque']}", flush=True)
    print(f"  Extra Lights / Cameras : {report['lights_count']} / {report['extra_cameras_count']}", flush=True)
    print(f"  Plinth Bounds (cm)     : {report['plinth_bounds_cm']}", flush=True)
    print(f"  Watch Bounds (cm)      : {report['watch_bounds_cm']}", flush=True)
    print(f"  Audit Errors ({len(errors)})      : {errors if errors else 'NONE - ALL CHECKS PASSED'}", flush=True)
    return report


# ===========================================================================
# 11. MASTER ENTRYPOINT
# ===========================================================================


def build_all(clear_scene: bool = True, save_path: str | None = OUTPUT_SCENE) -> tuple[str, dict[str, object]]:
    """Build complete Skeleton Tourbillon Watch + Slate Plinth + Arnold PBR Materials (NO lights/cameras/rendering)."""
    if clear_scene:
        cmds.file(new=True, force=True)

    cmds.currentUnit(linear="cm")
    cmds.upAxis(axis="y", rotateView=True)
    cmds.loadPlugin("mtoa", quiet=True)

    with suspend_refresh():
        root = ensure_group(SCENE_ROOT)
        geo_grp = ensure_group("GEO_GRP", root)
        tmpl_grp = ensure_group("TEMPLATES_GRP", geo_grp)
        cmds.setAttr(f"{tmpl_grp}.visibility", 0)

        watch_grp = ensure_group("Watch_Assembly_GRP", geo_grp)
        build_case_and_lugs(watch_grp, tmpl_grp)
        build_movement(watch_grp, tmpl_grp)
        build_dial_and_crystal(watch_grp, tmpl_grp)
        build_display_plinth(geo_grp, watch_grp)

        lib = build_materials()
        assign_materials_to_all_instances(root, lib)

    audit = audit_watch(root)

    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        cmds.file(rename=save_path)
        cmds.file(save=True, type="mayaAscii", force=True)
        log(f"=== SAVED SCENE: {save_path} ===")

    return root, audit


if __name__ == "__main__":
    import maya.standalone

    try:
        maya.standalone.initialize(name="python")
    except RuntimeError:
        pass

    _, report = build_all(clear_scene=True, save_path=OUTPUT_SCENE)
    if report.get("errors"):
        log(f"WARNING: Audit found {len(report['errors'])} issue(s)!")
    maya.standalone.uninitialize()
