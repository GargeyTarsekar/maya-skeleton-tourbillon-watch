"""Macro Lookdev, UV-Free Procedural PBR Shaders & Studio Lighting Rig
for the Luxury Mechanical Skeleton Tourbillon Watch (Maya 2024 + Arnold).

Opens SkeletonWatch_Tourbillon_ModelAndTex.ma (without rebuilding geometry),
upgrades all 8 Arnold shaders, builds 4-light macro studio rig under Watch_ROOT|LIGHTS_GRP,
builds 4 macro hero cameras (with Arnold DOF on Cam_Macro_Tourbillon) under Watch_ROOT|CAMERAS_GRP,
configures 1920x1080 PNG, AA=6, OIDN denoiser, wireframe AOV, runs self-checks,
and saves SkeletonWatch_Tourbillon_Lookdev_FINAL.ma.
"""

from __future__ import annotations

import contextlib
import math
import os

import maya.cmds as cmds


SRC_SCENE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes", "SkeletonWatch_Tourbillon_ModelAndTex.ma")
DST_SCENE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scenes", "SkeletonWatch_Tourbillon_Lookdev_FINAL.ma")
RENDER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "renders", "base")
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
    """Set absolute transform channels directly (never xform objectSpace)."""
    cmds.setAttr(f"{node}.translate", float(pos[0]), float(pos[1]), float(pos[2]), type="double3")
    cmds.setAttr(f"{node}.rotate", float(rot[0]), float(rot[1]), float(rot[2]), type="double3")
    cmds.setAttr(f"{node}.scale", float(scale[0]), float(scale[1]), float(scale[2]), type="double3")


def aim_rotation(pos: tuple[float, float, float], target: tuple[float, float, float]) -> tuple[float, float, float]:
    dx = target[0] - pos[0]
    dy = target[1] - pos[1]
    dz = target[2] - pos[2]
    horiz = math.hypot(dx, dz)
    pitch = math.degrees(math.atan2(dy, max(1e-6, horiz)))
    yaw = math.degrees(math.atan2(-dx, -dz))
    return (pitch, yaw, 0.0)


def srgb_to_acescg(r: float, g: float, b: float) -> tuple[float, float, float]:
    def _inv(c: float) -> float:
        c = max(0.0, min(1.0, float(c)))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    lr, lg, lb = _inv(r), _inv(g), _inv(b)
    ar = 0.613097 * lr + 0.339523 * lg + 0.047379 * lb
    ag = 0.070194 * lr + 0.916354 * lg + 0.013452 * lb
    ab = 0.020616 * lr + 0.109570 * lg + 0.869815 * lb
    return (max(0.0, ar), max(0.0, ag), max(0.0, ab))


def create_light_node(node_type: str, name: str, parent: str | None = None) -> tuple[str, str]:
    """Create a Maya/Arnold light safely checking nodeType == 'transform' before querying shape."""
    created = cmds.shadingNode(node_type, asLight=True, name=name)
    if cmds.nodeType(created) == "transform":
        xform = created
    else:
        parents = cmds.listRelatives(created, parent=True, fullPath=True) or []
        xform = parents[0] if parents else created
    if parent:
        xform = safe_parent(xform, parent)
    clean = clean_name(name)
    xform = cmds.rename(xform, clean)
    shapes = cmds.listRelatives(xform, shapes=True, fullPath=True) or []
    shape = cmds.rename(shapes[0], f"{clean}Shape") if shapes else xform
    return xform, shape


# ===========================================================================
# 1. MACRO-GRADE UV-FREE PROCEDURAL ARNOLD PBR SHADERS
# ===========================================================================


def _clear_old_shader_graph(mat_name: str, sg_name: str) -> tuple[str, str]:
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
    distortion: float = 0.25,
    color1: tuple[float, float, float] = (0.0, 0.0, 0.0),
    color2: tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> str:
    if cmds.objExists(name):
        cmds.delete(name)
    n = cmds.shadingNode("aiNoise", asTexture=True, name=name)
    safe_set_attr(n, "coordSpace", 0)
    safe_set_attr(n, "octaves", octaves)
    safe_set_attr(n, "distortion", distortion)
    safe_set_attr(n, "scale", scale[0], scale[1], scale[2], type="double3")
    safe_set_attr(n, "color1", color1[0], color1[1], color1[2], type="double3")
    safe_set_attr(n, "color2", color2[0], color2[1], color2[2], type="double3")
    return n


def _remap(name: str, plug: str, out_min: float, out_max: float) -> str:
    if cmds.objExists(name):
        cmds.delete(name)
    rv = cmds.shadingNode("remapValue", asUtility=True, name=name)
    safe_set_attr(rv, "inputMin", 0.0)
    safe_set_attr(rv, "inputMax", 1.0)
    safe_set_attr(rv, "outputMin", out_min)
    safe_set_attr(rv, "outputMax", out_max)
    cmds.connectAttr(plug, f"{rv}.inputValue", force=True)
    return rv


def _ao_multiply(prefix: str, color_plug: str, far_clip: float = 0.5, dark: float = 0.50) -> str:
    for n in (f"{prefix}_AO", f"{prefix}_AOMult"):
        if cmds.objExists(n):
            cmds.delete(n)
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
    if cmds.objExists(name):
        cmds.delete(name)
    bmp = cmds.shadingNode("aiBump2d", asUtility=True, name=name)
    safe_set_attr(bmp, "bumpHeight", height)
    cmds.connectAttr(plug, f"{bmp}.bumpMap", force=True)
    cmds.connectAttr(f"{bmp}.outValue", f"{mat}.normalCamera", force=True)
    return bmp


def upgrade_watch_materials(root: str = SCENE_ROOT) -> dict[str, str]:
    """Upgrade all 8 watch shaders to macro-grade UV-free Arnold PBR and reassign across instances."""
    cmds.loadPlugin("mtoa", quiet=True)
    cmds.colorManagementPrefs(edit=True, cmEnabled=True)
    try:
        cmds.colorManagementPrefs(edit=True, renderingSpaceName="ACEScg")
        cmds.colorManagementPrefs(edit=True, viewTransformName="ACES 1.0 SDR-video (sRGB)")
    except RuntimeError:
        pass

    # Clean up prior utility nodes
    for utype in ("aiNoise", "aiAmbientOcclusion", "aiMultiply", "aiBump2d", "remapValue"):
        for n in cmds.ls(type=utype) or []:
            if cmds.objExists(n):
                cmds.delete(n)

    # 1. Mat_Steel_Brushed: (0.68,0.70,0.73), metalness=1.0, rough 0.20..0.30, aniso=0.55
    m_sb, sg_sb = _clear_old_shader_graph("Mat_Steel_Brushed", "SG_Steel_Brushed")
    c_sb1 = (0.60, 0.62, 0.65)
    c_sb2 = (0.68, 0.70, 0.73)
    n_sb = _world_noise("SteelBrushed_MacroNoise", (28.0, 16.0, 14.0), octaves=4, distortion=0.14, color1=c_sb1, color2=c_sb2)
    cmds.connectAttr(_ao_multiply("SteelBrushed", f"{n_sb}.outColor", far_clip=0.5, dark=0.55), f"{m_sb}.baseColor", force=True)
    cmds.connectAttr(f"{_remap('SteelBrushed_Rough', f'{n_sb}.outColorR', 0.20, 0.30)}.outValue", f"{m_sb}.specularRoughness", force=True)
    safe_set_attr(m_sb, "base", 1.0)
    safe_set_attr(m_sb, "metalness", 1.0)
    safe_set_attr(m_sb, "specular", 1.0)
    safe_set_attr(m_sb, "specularAnisotropy", 0.55)
    _attach_bump(m_sb, f"{n_sb}.outColorR", 0.004, "SteelBrushed_Bump")

    # 2. Mat_Steel_Polished: (0.86,0.88,0.91), metalness=1.0, rough=0.04
    m_sp, sg_sp = _clear_old_shader_graph("Mat_Steel_Polished", "SG_Steel_Polished")
    c_sp1 = (0.83, 0.85, 0.88)
    c_sp2 = (0.86, 0.88, 0.91)
    n_sp = _world_noise("SteelPolished_MacroNoise", (24.0, 24.0, 24.0), octaves=3, distortion=0.08, color1=c_sp1, color2=c_sp2)
    cmds.connectAttr(_ao_multiply("SteelPolished", f"{n_sp}.outColor", far_clip=0.5, dark=0.68), f"{m_sp}.baseColor", force=True)
    safe_set_attr(m_sp, "base", 1.0)
    safe_set_attr(m_sp, "metalness", 1.0)
    safe_set_attr(m_sp, "specular", 1.0)
    safe_set_attr(m_sp, "specularRoughness", 0.04)

    # 3. Mat_Brass_Gears: (0.86,0.66,0.30), metalness=1.0, rough 0.16..0.25, AO darkening tooth roots
    m_bg, sg_bg = _clear_old_shader_graph("Mat_Brass_Gears", "SG_Brass_Gears")
    c_bg1 = (0.72, 0.52, 0.20)
    c_bg2 = (0.86, 0.66, 0.30)
    n_bg = _world_noise("BrassGears_MacroNoise", (22.0, 22.0, 22.0), octaves=4, distortion=0.18, color1=c_bg1, color2=c_bg2)
    cmds.connectAttr(_ao_multiply("BrassGears", f"{n_bg}.outColor", far_clip=0.5, dark=0.38), f"{m_bg}.baseColor", force=True)
    cmds.connectAttr(f"{_remap('BrassGears_Rough', f'{n_bg}.outColorR', 0.16, 0.25)}.outValue", f"{m_bg}.specularRoughness", force=True)
    safe_set_attr(m_bg, "base", 1.0)
    safe_set_attr(m_bg, "metalness", 1.0)
    safe_set_attr(m_bg, "specular", 1.0)
    _attach_bump(m_bg, f"{n_bg}.outColorR", 0.004, "BrassGears_Bump")

    # 4. Mat_Blued_Steel: (0.06,0.16,0.58), metalness=0.95, rough=0.11
    m_bs, sg_bs = _clear_old_shader_graph("Mat_Blued_Steel", "SG_Blued_Steel")
    c_bs1 = (0.04, 0.12, 0.46)
    c_bs2 = (0.06, 0.16, 0.58)
    n_bs = _world_noise("BluedSteel_MacroNoise", (20.0, 20.0, 20.0), octaves=3, distortion=0.12, color1=c_bs1, color2=c_bs2)
    cmds.connectAttr(_ao_multiply("BluedSteel", f"{n_bs}.outColor", far_clip=0.5, dark=0.55), f"{m_bs}.baseColor", force=True)
    safe_set_attr(m_bs, "base", 1.0)
    safe_set_attr(m_bs, "metalness", 0.95)
    safe_set_attr(m_bs, "specular", 1.0)
    safe_set_attr(m_bs, "specularRoughness", 0.11)
    _attach_bump(m_bs, f"{n_bs}.outColorR", 0.003, "BluedSteel_Bump")

    # 5. Mat_Ruby_Jewel: (0.75,0.03,0.14), trans=0.92, transColor=(0.95,0.04,0.20), IOR=1.77, rough=0.03
    m_rj, sg_rj = _clear_old_shader_graph("Mat_Ruby_Jewel", "SG_Ruby_Jewel")
    c_rb = (0.75, 0.03, 0.14)
    c_rt = (0.95, 0.04, 0.20)
    safe_set_attr(m_rj, "base", 0.04)
    safe_set_attr(m_rj, "baseColor", c_rb[0], c_rb[1], c_rb[2], type="double3")
    safe_set_attr(m_rj, "transmission", 0.92)
    safe_set_attr(m_rj, "transmissionColor", c_rt[0], c_rt[1], c_rt[2], type="double3")
    safe_set_attr(m_rj, "transmissionDepth", 0.35)
    safe_set_attr(m_rj, "specular", 1.0)
    safe_set_attr(m_rj, "specularIOR", 1.77)
    safe_set_attr(m_rj, "specularRoughness", 0.03)

    # 6. Mat_Sapphire_Glass: AR-coated sapphire (base=0.0, trans=0.98, IOR=1.77, rough=0.01, subtle blue AR coat)
    m_sg, sg_sg = _clear_old_shader_graph("Mat_Sapphire_Glass", "SG_Sapphire_Glass")
    c_coat = (0.75, 0.85, 1.0)
    safe_set_attr(m_sg, "base", 0.0)
    safe_set_attr(m_sg, "transmission", 0.98)
    safe_set_attr(m_sg, "specular", 0.55)
    safe_set_attr(m_sg, "specularIOR", 1.77)
    safe_set_attr(m_sg, "specularRoughness", 0.01)
    safe_set_attr(m_sg, "coat", 0.08)
    safe_set_attr(m_sg, "coatRoughness", 0.015)
    safe_set_attr(m_sg, "coatColor", c_coat[0], c_coat[1], c_coat[2], type="double3")

    # 7. Mat_Dark_Mainplate: (0.13,0.14,0.16), metalness=0.85, rough=0.36
    m_dm, sg_dm = _clear_old_shader_graph("Mat_Dark_Mainplate", "SG_Dark_Mainplate")
    c_dm1 = (0.12, 0.13, 0.15)
    c_dm2 = (0.15, 0.16, 0.19)
    n_dm = _world_noise("DarkMainplate_MacroNoise", (28.0, 28.0, 28.0), octaves=4, distortion=0.22, color1=c_dm1, color2=c_dm2)
    cmds.connectAttr(_ao_multiply("DarkMainplate", f"{n_dm}.outColor", far_clip=0.5, dark=0.58), f"{m_dm}.baseColor", force=True)
    safe_set_attr(m_dm, "base", 1.0)
    safe_set_attr(m_dm, "metalness", 0.85)
    safe_set_attr(m_dm, "specular", 0.85)
    safe_set_attr(m_dm, "specularRoughness", 0.36)
    _attach_bump(m_dm, f"{n_dm}.outColorR", 0.004, "DarkMainplate_Bump")

    # 8. Mat_Slate_Plinth: (0.06,0.065,0.075), rough=0.68, fine aiBump2d bumpHeight=0.012
    m_sl, sg_sl = _clear_old_shader_graph("Mat_Slate_Plinth", "SG_Slate_Plinth")
    c_sl1 = (0.048, 0.052, 0.060)
    c_sl2 = (0.06, 0.065, 0.075)
    n_sl = _world_noise("SlatePlinth_MacroNoise", (15.0, 15.0, 15.0), octaves=5, distortion=0.42, color1=c_sl1, color2=c_sl2)
    cmds.connectAttr(_ao_multiply("SlatePlinth", f"{n_sl}.outColor", far_clip=0.5, dark=0.48), f"{m_sl}.baseColor", force=True)
    safe_set_attr(m_sl, "base", 1.0)
    safe_set_attr(m_sl, "specular", 0.32)
    safe_set_attr(m_sl, "specularRoughness", 0.68)
    _attach_bump(m_sl, f"{n_sl}.outColorR", 0.012, "SlatePlinth_Bump")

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

    # Re-assign across EVERY visible mesh instance path via allPaths=True, long=True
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

    log(f"[Lookdev-Shaders] Upgraded 8 macro Arnold shaders across {count} mesh paths (aiOpaque=0 on Sapphire & Ruby).")
    return lib


# ===========================================================================
# 2. MACRO STUDIO LIGHTING RIG (Watch_ROOT|LIGHTS_GRP)
# ===========================================================================


def build_macro_lighting(root: str = SCENE_ROOT) -> str:
    """Build 4-light calibrated macro studio lighting rig (aiNormalize=0, .camera only)."""
    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.core as core
    core.createOptions()

    lights_grp = ensure_group("LIGHTS_GRP", root)

    # 1. SkyDome_Studio: dark neutral charcoal studio dome (camera=1) + broad studio bounce via Fill_Top_Card
    for old_rs in cmds.ls("SkyDome_Studio_RaySwitch*") or []:
        if cmds.objExists(old_rs):
            cmds.delete(old_rs)
    sky_x, sky_s = create_light_node("aiSkyDomeLight", "SkyDome_Studio", lights_grp)
    set_srt(sky_x, pos=(0.0, 2.0, 0.0))
    safe_set_attr(sky_s, "color", 0.035, 0.04, 0.05, type="double3")
    safe_set_attr(sky_s, "intensity", 0.75)
    safe_set_attr(sky_s, "aiExposure", 0.0)
    safe_set_attr(sky_s, "exposure", 0.0)
    safe_set_attr(sky_s, "camera", 1.0)
    safe_set_attr(sky_s, "aiSamples", 2)

    # Calibrated macro studio 3-point rig (aiNormalize=0, soft feathered circular studio cards):
    # - Key_Softbox_Warm forward-left (-18, 12, 14) rakes front lugs, gears & left bezel without blocking Hero crystal
    # - Rim_Strip_Cool right-rear (20, 9, -6) rakes fluted crown, crown guards, bezel rim & right lugs smoothly
    # - Fill_Top_Card wide overhead tent (3, 19, 3) wraps brushed/polished metal gradients softly without clipping white
    area_specs = (
        ("Key_Softbox_Warm", (-18.0, 12.0, 14.0), (0.0, 2.0, 0.0), (18.0, 14.0, 1.0), (1.0, 0.95, 0.88), 0.90, 3, 0.52, 0.85, 0.45),
        ("Rim_Strip_Cool", (20.0, 9.0, -6.0), (0.0, 2.0, 0.0), (14.0, 22.0, 1.0), (0.74, 0.86, 1.0), 0.95, 3, 0.52, 0.70, 0.50),
        ("Fill_Top_Card", (3.0, 19.0, 3.0), (0.0, 2.0, 0.0), (38.0, 32.0, 1.0), (0.90, 0.93, 0.98), -0.35, 2, 0.45, 1.00, 0.55),
    )
    for lname, pos, tgt, scl, srgb, exp, samp, spec_mul, roundness, soft_edge in area_specs:
        lx, ls = create_light_node("aiAreaLight", lname, lights_grp)
        set_srt(lx, pos=pos, rot=aim_rotation(pos, tgt), scale=scl)
        safe_set_attr(ls, "color", srgb[0], srgb[1], srgb[2], type="double3")
        safe_set_attr(ls, "intensity", 1.0)
        safe_set_attr(ls, "aiExposure", exp)
        safe_set_attr(ls, "exposure", exp)
        safe_set_attr(ls, "aiNormalize", 0)
        safe_set_attr(ls, "normalize", 0)
        safe_set_attr(ls, "aiSpecular", spec_mul)
        safe_set_attr(ls, "aiRoundness", roundness)
        safe_set_attr(ls, "aiSoftEdge", soft_edge)
        safe_set_attr(ls, "aiSamples", samp)
        # Use .camera strictly if present (aiAreaLight defaults aiCamera=0.0)
        safe_set_attr(ls, "camera", 0.0)

    log("[Lookdev-Lights] Built SkyDome_Studio, Key_Softbox_Warm, Rim_Strip_Cool & Fill_Top_Card under LIGHTS_GRP.")
    return lights_grp


# ===========================================================================
# 3. 4 MACRO HERO CAMERAS, ARNOLD SETTINGS, OIDN & WIREFRAME AOV
# ===========================================================================


def build_cameras_and_render_settings(root: str = SCENE_ROOT) -> str:
    """Create 4 macro hero cameras under CAMERAS_GRP and configure 1920x1080 AA=6 + OIDN + wireframe AOV."""
    cmds.loadPlugin("mtoa", quiet=True)
    import mtoa.aovs as aovs
    import mtoa.core as core
    core.createOptions()

    cams_grp = ensure_group("CAMERAS_GRP", root)

    for def_cam in ("perspShape", "topShape", "frontShape", "sideShape"):
        safe_set_attr(def_cam, "renderable", 0)
        safe_set_attr(def_cam, "nearClipPlane", 0.05)
        safe_set_attr(def_cam, "farClipPlane", 500.0)

    # Locate exact tilted world centers for Tourbillon cage & Watch dial center
    tourb_bb = cmds.exactWorldBoundingBox("Tourbillon_CageCenterCap_M_SteelBrushed_GEO")
    tourb_world = (
        0.5 * (tourb_bb[0] + tourb_bb[3]),
        0.5 * (tourb_bb[1] + tourb_bb[4]),
        0.5 * (tourb_bb[2] + tourb_bb[5]),
    )
    dial_bb = cmds.exactWorldBoundingBox("Hands_CenterCap_M_SteelPolished_GEO")
    dial_world = (
        0.5 * (dial_bb[0] + dial_bb[3]),
        0.5 * (dial_bb[1] + dial_bb[4]),
        0.5 * (dial_bb[2] + dial_bb[5]),
    )

    macro_pos = (1.6, 3.4, 3.8)
    macro_focus_dist = math.dist(macro_pos, tourb_world)

    # Framed along exact hero directions at macro 85-95 mm focal length so full watch & lugs fit cleanly without clipping
    cam_specs = (
        ("Cam_Hero_3Q", (11.6, 8.6, 14.4), (0.0, 2.35, 0.05), 85.0, False),
        ("Cam_Macro_Tourbillon", macro_pos, tourb_world, 90.0, True),
        ("Cam_Top_Dial", (0.0, 23.0, 11.4), dial_world, 85.0, False),
        ("Cam_Side_Crown", (14.8, 4.4, 4.4), (0.2, 2.35, 0.0), 85.0, False),
    )
    for cname, pos, tgt, focal, enable_dof in cam_specs:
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
        cam_s = cmds.rename(cam_s, f"{cname}Shape")
        set_srt(cam_x, pos=pos, rot=aim_rotation(pos, tgt))
        safe_set_attr(cam_s, "renderable", 1)
        safe_set_attr(cam_s, "displayFilmGate", 0)
        safe_set_attr(cam_s, "displayResolution", 1)
        if enable_dof:
            safe_set_attr(cam_s, "aiEnableDOF", 1)
            safe_set_attr(cam_s, "aiApertureSize", 0.04)
            safe_set_attr(cam_s, "aiFocusDistance", macro_focus_dist)
            safe_set_attr(cam_s, "focusDistance", macro_focus_dist)

    # Arnold Render Settings: 1920x1080 PNG, AA=6, GIDiffuseDepth=3, GISpecularDepth=4, GITransmissionDepth=6
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    cmds.setAttr("defaultResolution.width", 1920)
    cmds.setAttr("defaultResolution.height", 1080)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 16.0 / 9.0)
    cmds.setAttr("defaultResolution.pixelAspect", 1.0)
    safe_set_attr("defaultArnoldDriver", "ai_translator", "png", type="string")
    safe_set_attr("defaultArnoldDriver", "mergeAOVs", 0)
    cmds.setAttr("defaultRenderGlobals.imageFilePrefix", "watch_renders/<Camera>_<RenderPass>", type="string")

    safe_set_attr("defaultArnoldRenderOptions", "AASamples", 6)
    safe_set_attr("defaultArnoldRenderOptions", "GIDiffuseSamples", 2)
    safe_set_attr("defaultArnoldRenderOptions", "GIDiffuseDepth", 3)
    safe_set_attr("defaultArnoldRenderOptions", "GISpecularSamples", 2)
    safe_set_attr("defaultArnoldRenderOptions", "GISpecularDepth", 4)
    safe_set_attr("defaultArnoldRenderOptions", "GITransmissionSamples", 2)
    safe_set_attr("defaultArnoldRenderOptions", "GITransmissionDepth", 6)

    for old_im in cmds.ls(type=["aiImagerDenoiserOidn", "aiImagerDenoiserOptix"]) or []:
        cmds.delete(old_im)
    imager = None
    for itype in ("aiImagerDenoiserOidn", "aiImagerDenoiserOptix"):
        try:
            imager = cmds.shadingNode(itype, asUtility=True, name="Watch_OIDN_Denoiser")
            break
        except RuntimeError:
            continue
    if imager:
        cmds.connectAttr(f"{imager}.message", "defaultArnoldRenderOptions.imagers[0]", force=True)

    # Tuple-safe Wireframe AOV
    if cmds.objExists("Wireframe_AOV_Shader"):
        cmds.delete("Wireframe_AOV_Shader")
    wf = cmds.shadingNode("aiWireframe", asShader=True, name="Wireframe_AOV_Shader")
    safe_set_attr(wf, "edgeType", 1)
    safe_set_attr(wf, "lineWidth", 0.65)
    safe_set_attr(wf, "lineColor", 0.12, 0.13, 0.15, type="double3")
    safe_set_attr(wf, "fillColor", 0.88, 0.88, 0.89, type="double3")

    aov_iface = aovs.AOVInterface()
    aov_map = dict(aov_iface.getAOVNodes(names=True))
    aov_node = aov_map.get("wireframe")
    if not aov_node:
        aov_node = aov_iface.addAOV("wireframe").node
    cmds.connectAttr(f"{wf}.outColor", f"{aov_node}.defaultValue", force=True)

    log(f"[Lookdev-Cameras] Built 4 macro cameras (DOF focus={macro_focus_dist:.3f} cm), AA=6, OIDN & wireframe AOV.")
    return cams_grp


# ===========================================================================
# 4. SELF-CHECK AUDIT & OPTIONAL VISUAL VERIFICATION RENDER
# ===========================================================================


def audit_lookdev(root: str = SCENE_ROOT) -> dict[str, object]:
    """Verify 0 on lambert1, aiOpaque=0 on sapphire & rubies, 4 lights in LIGHTS_GRP, 4 renderable cameras."""
    errors: list[str] = []

    allowed = {"persp", "top", "front", "side", root}
    orphans = [t for t in (cmds.ls(assemblies=True) or []) if t not in allowed]
    if orphans:
        errors.append(f"Orphaned world assemblies: {orphans}")

    for sub in ("GEO_GRP", "LIGHTS_GRP", "CAMERAS_GRP"):
        if not cmds.objExists(f"{root}|{sub}"):
            errors.append(f"Missing required group: {root}|{sub}")

    all_meshes = cmds.ls(root, dag=True, allPaths=True, type="mesh", noIntermediate=True, long=True) or []
    init_members = set(cmds.sets("initialShadingGroup", query=True) or [])
    on_lambert1 = [m for m in all_meshes if (m in init_members or m.split("|")[-1] in init_members)]
    if on_lambert1:
        errors.append(f"{len(on_lambert1)} meshes on lambert1: {on_lambert1[:4]}")

    trans_meshes = [m for m in all_meshes if ("_M_Sapphire_" in m or "_M_Ruby_" in m)]
    bad_opaque = [m for m in trans_meshes if cmds.getAttr(f"{m}.aiOpaque") != 0]
    if bad_opaque:
        errors.append(f"{len(bad_opaque)} sapphire/ruby shapes missing aiOpaque=0: {bad_opaque[:4]}")

    lights = cmds.listRelatives(f"{root}|LIGHTS_GRP", children=True, fullPath=True) or []
    if len(lights) != 4:
        errors.append(f"Expected 4 lights under LIGHTS_GRP, found {len(lights)}")

    cams = cmds.listRelatives(f"{root}|CAMERAS_GRP", children=True, fullPath=True) or []
    renderable_cams = [
        c for c in cams if cmds.getAttr(f"{cmds.listRelatives(c, shapes=True, fullPath=True)[0]}.renderable")
    ]
    if len(renderable_cams) != 4:
        errors.append(f"Expected 4 renderable cameras under CAMERAS_GRP, found {len(renderable_cams)}")

    report = {
        "errors": errors,
        "mesh_paths": len(all_meshes),
        "on_lambert1": len(on_lambert1),
        "sapphire_ruby_opaque0_count": len(trans_meshes) - len(bad_opaque),
        "lights_count": len(lights),
        "renderable_cameras": len(renderable_cams),
    }

    print("=== TOURBILLON WATCH LOOKDEV AUDIT ===", flush=True)
    print(f"  Mesh Paths Shaded          : {report['mesh_paths']}", flush=True)
    print(f"  Meshes on lambert1         : {report['on_lambert1']}", flush=True)
    print(f"  Sapphire+Ruby aiOpaque=0   : {report['sapphire_ruby_opaque0_count']} / {len(trans_meshes)}", flush=True)
    print(f"  Lights under LIGHTS_GRP    : {report['lights_count']}", flush=True)
    print(f"  Renderable Cameras         : {report['renderable_cameras']}", flush=True)
    print(f"  Audit Errors ({len(errors)})          : {errors if errors else 'NONE - ALL CHECKS PASSED'}", flush=True)
    return report


def render_verification_views(
    output_dir: str = RENDER_DIR,
    width: int = 960,
    height: int = 540,
    aa_samples: int = 3,
    include_wireframe: bool = False,
) -> dict[str, str]:
    """Render all 4 macro hero cameras without altering the saved scene's AA=6 settings."""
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
        ("Cam_Hero_3Q", "watch_hero_3q"),
        ("Cam_Macro_Tourbillon", "watch_macro_tourbillon"),
        ("Cam_Top_Dial", "watch_top_dial"),
        ("Cam_Side_Crown", "watch_side_crown"),
    )
    outs: dict[str, str] = {}
    for cname, tag in cams:
        for cn, _ in cams:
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

    for cn, _ in cams:
        safe_set_attr(f"{cn}Shape", "renderable", 1)
    if wf_aov:
        safe_set_attr(wf_aov, "enabled", 1)
    safe_set_attr("defaultArnoldRenderOptions", "AASamples", prev_aa)
    cmds.setAttr("defaultRenderGlobals.imageFilePrefix", prev_pref, type="string")
    return outs


def run_lookdev(
    src_scene: str = SRC_SCENE,
    dst_scene: str = DST_SCENE,
    verify_dir: str | None = None,
    verify_w: int = 960,
    verify_h: int = 540,
    verify_aa: int = 3,
    verify_wf: bool = False,
) -> dict[str, object]:
    if not os.path.exists(src_scene):
        raise FileNotFoundError(f"Missing model scene: {src_scene}")

    log(f"Opening {src_scene} ...")
    cmds.file(src_scene, open=True, force=True)

    with suspend_refresh():
        upgrade_watch_materials(SCENE_ROOT)
        build_macro_lighting(SCENE_ROOT)
        build_cameras_and_render_settings(SCENE_ROOT)

    report = audit_lookdev(SCENE_ROOT)

    os.makedirs(os.path.dirname(dst_scene), exist_ok=True)
    cmds.file(rename=dst_scene)
    cmds.file(save=True, type="mayaAscii", force=True)
    log(f"=== SAVED LOOKDEV SCENE: {dst_scene} ===")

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

    vdir = os.environ.get("WATCH_VERIFY_DIR", RENDER_DIR)
    vw = int(os.environ.get("WATCH_VERIFY_W", "960"))
    vh = int(os.environ.get("WATCH_VERIFY_H", "540"))
    vaa = int(os.environ.get("WATCH_VERIFY_AA", "3"))
    vwf = os.environ.get("WATCH_VERIFY_WF", "0") == "1"

    rep = run_lookdev(
        src_scene=SRC_SCENE,
        dst_scene=DST_SCENE,
        verify_dir=vdir,
        verify_w=vw,
        verify_h=vh,
        verify_aa=vaa,
        verify_wf=vwf,
    )
    if rep.get("errors"):
        log(f"WARNING: Lookdev audit reported {len(rep['errors'])} error(s)!")
    maya.standalone.uninitialize()
