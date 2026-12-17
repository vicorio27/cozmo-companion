"""Build the 3D Cozmo twin model (.glb) headlessly with Blender.

The design follows the real Anki Cozmo (white glossy shell, warm-grey panels,
red highlights, big curved black visor with the live OLED eyes, red-ringed
circular ear hubs, top crest, backpack LEDs, tank treads with white hubcaps and
red slots, and the white U-shaped lift fork carried by twin parallel linkage
arms on each side).

Usage (Blender 4.x):
    blender --background --python tools/build_cozmo_glb.py

Output:
    companion/static/assets/cozmo_twin.glb

The exported scene has top-level nodes expected by companion/static/twin3d.js:
- RobotRoot (static body/treads), with children Head (pivot) and Lift (pivot)
- Cube (animated by the web viewer)
- Charger (shown/hidden by the web viewer)

Coordinates follow the Three.js viewer convention: +X right, +Y up, +Z front.
Blender is Z-up / -Y front, so T(x, y, z) maps viewer coords to Blender coords.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "companion" / "static" / "assets" / "cozmo_twin.glb"


def T(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Three.js (x right, y up, z front) -> Blender (x right, y back, z up)."""
    return (x, -z, y)


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.render.fps = 30


def make_mat(
    name: str,
    color: tuple[float, float, float],
    roughness: float = 0.4,
    metallic: float = 0.0,
    clearcoat: float = 0.0,
    emission: tuple[float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        return mat
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    if emission is not None:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def link(obj: bpy.types.Object, parent: bpy.types.Object | None) -> bpy.types.Object:
    if parent is not None:
        obj.parent = parent
    return obj


def finish_mesh(
    obj: bpy.types.Object,
    bevel: float = 0.0,
    segments: int = 3,
    smooth: bool = True,
    bevel_cap_only: bool = False,
) -> None:
    """Apply bevel + weighted smooth normals on the active mesh object."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        if bevel_cap_only:
            mod.limit_method = "ANGLE"
            mod.angle_limit = math.radians(35)
        else:
            mod.limit_method = "NONE"
        mod.harden_normals = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if smooth:
        bpy.ops.object.shade_smooth()
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        wn.weight = 50
        bpy.ops.object.modifier_apply(modifier=wn.name)
    obj.select_set(False)


def empty(name: str, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_size = 0.2
    return link(obj, parent)


def apply_viewer_rotation(obj: bpy.types.Object, rot: tuple[float, float, float]) -> None:
    """Set a rotation expressed in viewer axes (x right, y up, z front)."""
    rx, ry, rz = rot
    from mathutils import Matrix

    m_z = Matrix.Rotation(-rz, 4, "Y")
    m_x = Matrix.Rotation(rx, 4, "X")
    m_y = Matrix.Rotation(ry, 4, "Z")
    mat = m_z @ m_x @ m_y
    obj.rotation_euler = mat.to_euler()


def box(
    name: str,
    size: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.05,
    segments: int = 3,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Create a beveled box. All coords are in viewer (x,y,z) space."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    # Viewer size (w, h, d) -> Blender scale (w, d, h).
    obj.scale = (size[0], size[2], size[1])
    finish_mesh(obj, bevel=bevel, segments=segments, smooth=True)
    obj.data.materials.append(mat)
    link(obj, parent)
    obj.location = T(*loc)
    if rot != (0.0, 0.0, 0.0):
        apply_viewer_rotation(obj, rot)
    return obj


def cyl(
    name: str,
    radius: float,
    depth: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    axis: str = "y",
    bevel: float = 0.015,
    segments: int = 3,
    vertices: int = 32,
) -> bpy.types.Object:
    """Create a cylinder whose axis is a viewer axis ('x', 'y' or 'z')."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    if axis == "x":
        obj.rotation_euler = (0.0, math.pi / 2, 0.0)  # Blender Z -> X
    elif axis == "z":
        obj.rotation_euler = (math.pi / 2, 0.0, 0.0)  # Blender Z -> -Y (viewer Z)
    finish_mesh(obj, bevel=bevel, segments=segments, smooth=True, bevel_cap_only=True)
    obj.data.materials.append(mat)
    link(obj, parent)
    obj.location = T(*loc)
    return obj


def sphere(
    name: str,
    radius: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=radius, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    link(obj, parent)
    obj.location = T(*loc)
    return obj


def taper_vertices_x(obj: bpy.types.Object, z_bottom: float, z_top: float, bottom_scale: float, top_scale: float = 1.0) -> None:
    """Taper a mesh along viewer Y (Blender Z) by scaling X between two heights."""
    mesh = obj.data
    span = max(1e-5, z_top - z_bottom)
    for v in mesh.vertices:
        t = max(0.0, min(1.0, (v.co.z - z_bottom) / span))
        factor = bottom_scale + (top_scale - bottom_scale) * t
        v.co.x *= factor
    mesh.update()


def viewer_mesh(
    name: str,
    verts: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    segments: int = 2,
    smooth: bool = True,
) -> bpy.types.Object:
    """Create a mesh from viewer-space vertices/faces (relative to loc)."""
    bverts = [T(*v) for v in verts]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(bverts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    finish_mesh(obj, bevel=bevel, segments=segments, smooth=smooth)
    link(obj, parent)
    obj.location = T(*loc)
    return obj


def rounded_rect_points(width: float, height: float, radius: float, seg: int = 7) -> list[tuple[float, float]]:
    """CCW rounded-rectangle outline in a 2D (u, v) plane."""
    r = max(0.001, min(radius, width / 2 - 0.001, height / 2 - 0.001))
    hw, hh = width / 2 - r, height / 2 - r
    pts: list[tuple[float, float]] = []
    corners = [
        (hw, hh, 0.0, math.pi / 2),
        (-hw, hh, math.pi / 2, math.pi),
        (-hw, -hh, math.pi, 3 * math.pi / 2),
        (hw, -hh, 3 * math.pi / 2, 2 * math.pi),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(seg + 1):
            a = a0 + (a1 - a0) * i / seg
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def rounded_slab_z(
    name: str,
    width: float,
    height: float,
    depth: float,
    radius: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.012,
    seg: int = 7,
) -> bpy.types.Object:
    """Rounded-rectangle prism in the XY plane, extruded along Z."""
    pts = rounded_rect_points(width, height, radius, seg)
    n = len(pts)
    hz = depth / 2
    verts = [(u, v, hz) for u, v in pts] + [(u, v, -hz) for u, v in pts]
    faces: list[tuple[int, ...]] = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return viewer_mesh(name, verts, faces, mat, parent, loc, bevel=bevel, segments=2)


def rounded_slab_x(
    name: str,
    depth_x: float,
    height: float,
    width_z: float,
    radius: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.012,
    seg: int = 7,
) -> bpy.types.Object:
    """Rounded-rectangle prism in the ZY plane, extruded along X."""
    pts = rounded_rect_points(width_z, height, radius, seg)  # (u=z, v=y)
    n = len(pts)
    hx = depth_x / 2
    verts = [(hx, v, u) for u, v in pts] + [(-hx, v, u) for u, v in pts]
    faces: list[tuple[int, ...]] = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return viewer_mesh(name, verts, faces, mat, parent, loc, bevel=bevel, segments=2)


def rounded_slab_y(
    name: str,
    width_x: float,
    depth_z: float,
    height_y: float,
    radius: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    parent: bpy.types.Object | None = None,
    bevel: float = 0.012,
    seg: int = 7,
) -> bpy.types.Object:
    """Rounded-rectangle prism in the XZ plane, extruded along Y (horizontal plate)."""
    pts = rounded_rect_points(width_x, depth_z, radius, seg)  # (u=x, v=z)
    n = len(pts)
    hy = height_y / 2
    verts = [(u, hy, v) for u, v in pts] + [(u, -hy, v) for u, v in pts]
    faces: list[tuple[int, ...]] = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return viewer_mesh(name, verts, faces, mat, parent, loc, bevel=bevel, segments=2)


def convex_hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Monotonic chain convex hull (CCW) in 2D."""
    pts = sorted(set((round(u, 6), round(v, 6)) for u, v in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def track_belt_and_lugs(
    side: int,
    x_center: float,
    width: float,
    front_c: tuple[float, float],
    front_r: float,
    rear_c: tuple[float, float],
    rear_r: float,
    thickness: float,
    mats: dict,
    parent: bpy.types.Object,
) -> None:
    """Extruded convex-hull rubber track around the front/rear wheels + lugs."""
    fz, fy = front_c
    rz, ry = rear_c
    samples: list[tuple[float, float]] = []
    for (cz, cy, r) in ((fz, fy, front_r + thickness), (rz, ry, rear_r + thickness)):
        for i in range(40):
            a = 2 * math.pi * i / 40
            samples.append((cz + r * math.cos(a), cy + r * math.sin(a)))
    hull = convex_hull(samples)  # (z, y) CCW
    n = len(hull)
    hx = width / 2
    verts = [(x_center + hx, y, z) for z, y in hull] + [(x_center - hx, y, z) for z, y in hull]
    faces: list[tuple[int, ...]] = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    viewer_mesh(
        f"TrackBelt_{'L' if side < 0 else 'R'}", verts, faces, mats["rubber"],
        parent=parent, bevel=0.014, segments=2,
    )

    # Rubber lugs evenly spaced along the outer hull perimeter.
    seg_len = [math.hypot(hull[(i + 1) % n][0] - hull[i][0], hull[(i + 1) % n][1] - hull[i][1]) for i in range(n)]
    perimeter = sum(seg_len)
    count = max(16, int(round(perimeter / 0.105)))
    spacing = perimeter / count
    for k in range(count):
        dist = (k + 0.5) * spacing
        acc = 0.0
        for i in range(n):
            if acc + seg_len[i] >= dist or i == n - 1:
                t = (dist - acc) / max(1e-6, seg_len[i])
                p0 = hull[i]
                p1 = hull[(i + 1) % n]
                pz = p0[0] + (p1[0] - p0[0]) * t
                py = p0[1] + (p1[1] - p0[1]) * t
                tz = p1[0] - p0[0]
                ty = p1[1] - p0[1]
                tl = max(1e-6, math.hypot(tz, ty))
                tz /= tl
                ty /= tl
                nz, ny = ty, -tz  # outward for CCW
                phi = math.atan2(nz, ny)
                box(
                    f"Lug_{'L' if side < 0 else 'R'}_{k}",
                    (width * 0.90, 0.034, 0.068),
                    (x_center, py + ny * 0.012, pz + nz * 0.012),
                    mats["rubber"], parent=parent, bevel=0.010, segments=2, rot=(phi, 0.0, 0.0),
                )
                break
            acc += seg_len[i]


def build() -> None:
    reset_scene()

    mats = {
        "white": make_mat("WhitePlastic", (0.86, 0.84, 0.79), roughness=0.30, metallic=0.02, clearcoat=0.40),
        "beige": make_mat("WarmBeige", (0.47, 0.39, 0.27), roughness=0.38, metallic=0.28, clearcoat=0.30),
        "panel": make_mat("WarmGrey", (0.42, 0.40, 0.36), roughness=0.46, metallic=0.24),
        "chassis": make_mat("ChassisGrey", (0.20, 0.19, 0.18), roughness=0.5, metallic=0.38),
        "silver": make_mat("Silver", (0.70, 0.70, 0.69), roughness=0.26, metallic=0.78),
        "dark": make_mat("DarkMetal", (0.035, 0.04, 0.045), roughness=0.42, metallic=0.45),
        "rubber": make_mat("Rubber", (0.012, 0.013, 0.015), roughness=0.92, metallic=0.02),
        "red": make_mat("CozmoRed", (0.42, 0.012, 0.020), roughness=0.36, metallic=0.05, clearcoat=0.35),
        "cyan": make_mat("CrestGem", (0.03, 0.36, 0.55), roughness=0.22, metallic=0.05, emission=(0.12, 0.72, 1.0), emission_strength=1.8),
        "glass": make_mat("FaceGlass", (0.004, 0.006, 0.010), roughness=0.06, metallic=0.0, clearcoat=1.0),
        "led": make_mat(
            "BackpackLED", (0.02, 0.04, 0.03), roughness=0.3, metallic=0.1,
            emission=(0.18, 0.8, 0.44), emission_strength=1.5,
        ),
        "charger_led": make_mat(
            "ChargerLED", (0.03, 0.08, 0.05), roughness=0.35, metallic=0.0,
            emission=(0.18, 0.8, 0.44), emission_strength=0.0,
        ),
        "charger": make_mat("ChargerBody", (0.52, 0.52, 0.50), roughness=0.42, metallic=0.10, clearcoat=0.2),
        "cube_blue": make_mat("CubeBlue", (0.15, 0.45, 0.95), roughness=0.3, emission=(0.3, 0.64, 1.0), emission_strength=1.6),
        "cube_green": make_mat("CubeGreen", (0.15, 0.75, 0.4), roughness=0.3, emission=(0.18, 0.8, 0.44), emission_strength=1.6),
        "cube_orange": make_mat("CubeOrange", (0.95, 0.55, 0.15), roughness=0.3, emission=(1.0, 0.62, 0.26), emission_strength=1.6),
        "cube_pink": make_mat("CubePink", (0.9, 0.28, 0.7), roughness=0.3, emission=(1.0, 0.37, 0.82), emission_strength=1.6),
    }

    # ---------------- Robot hierarchy ----------------
    robot = empty("RobotRoot")
    head = empty("Head", robot)
    head.location = T(0.0, 1.14, -0.02)
    lift = empty("Lift", robot)
    lift.location = T(0.0, 0.78, -0.22)

    TRACK_X = 0.62
    TRACK_W = 0.31
    FRONT_Z, FRONT_Y, FRONT_R = 0.33, 0.35, 0.235
    REAR_Z, REAR_Y, REAR_R = -0.28, 0.295, 0.17
    BELT_T = 0.06

    # ---------------- Treads, wheels, hubs ----------------
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        track_belt_and_lugs(
            side, side * TRACK_X, TRACK_W,
            (FRONT_Z, FRONT_Y), FRONT_R, (REAR_Z, REAR_Y), REAR_R,
            BELT_T, mats, robot,
        )
        # Wheel bodies (dark rubber).
        cyl(f"WheelFront_{tag}", FRONT_R, TRACK_W, (side * TRACK_X, FRONT_Y, FRONT_Z),
            mats["rubber"], parent=robot, axis="x", bevel=0.02)
        cyl(f"WheelRear_{tag}", REAR_R, TRACK_W, (side * TRACK_X, REAR_Y, REAR_Z),
            mats["rubber"], parent=robot, axis="x", bevel=0.02)

        # Big front hubcap: white disc, three red slots, centre cap with dark ring.
        hub_x = side * (TRACK_X + TRACK_W / 2 + 0.012)
        cyl(f"HubFront_{tag}", 0.218, 0.05, (hub_x, FRONT_Y, FRONT_Z),
            mats["white"], parent=robot, axis="x", bevel=0.018, vertices=40)
        cyl(f"HubFrontInset_{tag}", 0.175, 0.02, (side * (abs(hub_x) + 0.024), FRONT_Y, FRONT_Z),
            mats["panel"], parent=robot, axis="x", bevel=0.008, vertices=40)
        for k, angle in enumerate((90.0, 210.0, 330.0)):
            a = math.radians(angle)
            dy, dz = math.sin(a), math.cos(a)
            phi = math.atan2(dz, dy)
            r0 = 0.138
            box(
                f"HubSlot_{tag}_{k}", (0.024, 0.092, 0.082),
                (side * (abs(hub_x) + 0.040), FRONT_Y + dy * r0, FRONT_Z + dz * r0),
                mats["red"], parent=robot, bevel=0.022, segments=3, rot=(phi, 0.0, 0.0),
            )
        cap_x = side * (abs(hub_x) + 0.036)
        cyl(f"HubCap_{tag}", 0.080, 0.030, (cap_x, FRONT_Y, FRONT_Z),
            mats["white"], parent=robot, axis="x", bevel=0.010, vertices=32)
        cyl(f"HubCapRing_{tag}", 0.052, 0.014, (side * (abs(cap_x) + 0.018), FRONT_Y, FRONT_Z),
            mats["dark"], parent=robot, axis="x", bevel=0.003, vertices=28)
        cyl(f"HubCapCenter_{tag}", 0.040, 0.020, (side * (abs(cap_x) + 0.024), FRONT_Y, FRONT_Z),
            mats["white"], parent=robot, axis="x", bevel=0.006, vertices=28)

        # Smaller rear hubcap.
        rcap_x = side * (TRACK_X + TRACK_W / 2 + 0.012)
        cyl(f"HubRear_{tag}", 0.168, 0.05, (rcap_x, REAR_Y, REAR_Z),
            mats["white"], parent=robot, axis="x", bevel=0.016, vertices=36)
        cyl(f"HubRearInset_{tag}", 0.130, 0.02, (side * (abs(rcap_x) + 0.024), REAR_Y, REAR_Z),
            mats["panel"], parent=robot, axis="x", bevel=0.008, vertices=32)
        for k, angle in enumerate((90.0, 210.0, 330.0)):
            a = math.radians(170.0 + angle)
            dy, dz = math.sin(a), math.cos(a)
            box(
                f"HubRearSlot_{tag}_{k}", (0.02, 0.062, 0.05),
                (side * (abs(rcap_x) + 0.038), REAR_Y + dy * 0.086, REAR_Z + dz * 0.086),
                mats["red"], parent=robot, bevel=0.018, segments=2, rot=(math.atan2(dz, dy), 0.0, 0.0),
            )
        cyl(f"HubRearCap_{tag}", 0.060, 0.028, (side * (abs(rcap_x) + 0.032), REAR_Y, REAR_Z),
            mats["white"], parent=robot, axis="x", bevel=0.010, vertices=28)
        cyl(f"HubRearRing_{tag}", 0.038, 0.012, (side * (abs(rcap_x) + 0.050), REAR_Y, REAR_Z),
            mats["dark"], parent=robot, axis="x", bevel=0.003, vertices=24)
        cyl(f"HubRearCenter_{tag}", 0.028, 0.016, (side * (abs(rcap_x) + 0.054), REAR_Y, REAR_Z),
            mats["white"], parent=robot, axis="x", bevel=0.005, vertices=24)

        # Grey rocker panel between the wheels on the outer face of the belt.
        rounded_slab_x(
            f"Rocker_{tag}", 0.055, 0.26, 0.24, 0.065,
            (side * (TRACK_X + TRACK_W / 2 + 0.030), 0.34, -0.02),
            mats["beige"], parent=robot, bevel=0.010,
        )
        for vk, vy in enumerate((0.30, 0.34, 0.38)):
            box(
                f"RockerVent_{tag}_{vk}", (0.018, 0.018, 0.12),
                (side * (TRACK_X + TRACK_W / 2 + 0.062), vy, 0.0),
                mats["chassis"], parent=robot, bevel=0.006, segments=2,
            )
        # Grey upper fender strip above the track.
        rounded_slab_x(
            f"RearFender_{tag}", 0.06, 0.16, 0.46, 0.07,
            (side * (TRACK_X + 0.04), 0.59, -0.10),
            mats["beige"], parent=robot, bevel=0.010,
        )

    # ---------------- Underbody / chassis ----------------
    box("Underbody", (1.02, 0.26, 0.98), (0.0, 0.38, -0.02), mats["chassis"], parent=robot, bevel=0.10, segments=4)
    box("Belly", (0.86, 0.14, 0.78), (0.0, 0.27, -0.02), mats["dark"], parent=robot, bevel=0.07, segments=3)

    # ---------------- Torso ----------------
    box("Torso", (1.16, 0.68, 0.96), (0.0, 0.79, -0.14), mats["beige"], parent=robot, bevel=0.26, segments=7)
    # Shoulder humps flanking the head, like the rounded torso of the real Cozmo.
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        box(f"ShoulderHump_{tag}", (0.32, 0.34, 0.56), (side * 0.36, 0.96, -0.08), mats["beige"], parent=robot, bevel=0.12, segments=4)
    # Rounded beige chest behind the open fork, with a round camera sensor in the middle.
    box("ChestShield", (0.90, 0.60, 0.24), (0.0, 0.68, 0.255), mats["beige"], parent=robot, bevel=0.12, segments=5)
    cyl("ChestRing", 0.068, 0.035, (0.0, 0.65, 0.375), mats["silver"], parent=robot, axis="z", bevel=0.012, vertices=28)
    cyl("ChestLens", 0.048, 0.045, (0.0, 0.65, 0.392), mats["dark"], parent=robot, axis="z", bevel=0.010, vertices=28)
    cyl("ChestGlass", 0.026, 0.02, (0.0, 0.65, 0.410), mats["rubber"], parent=robot, axis="z", bevel=0.006, vertices=20)
    box("ChestBrow", (0.56, 0.06, 0.08), (0.0, 0.955, 0.30), mats["white"], parent=robot, bevel=0.022, segments=2)
    # Red collar flashes at the shoulders.
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        box(f"CollarRed_{tag}", (0.07, 0.10, 0.34), (side * 0.56, 0.94, -0.02), mats["red"], parent=robot, bevel=0.022, segments=2)
    # Rear lower shell (beige) with vents like the back of the reference model.
    box("RearRump", (0.94, 0.48, 0.50), (0.0, 0.59, -0.50), mats["beige"], parent=robot, bevel=0.18, segments=5)
    for vk, vy in enumerate((0.42, 0.48, 0.54)):
        box(f"RearVent_{vk}", (0.58, 0.028, 0.025), (0.0, vy, -0.758), mats["chassis"], parent=robot, bevel=0.008, segments=2)
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        box(f"SideTrim_{tag}", (0.04, 0.10, 0.38), (side * 0.565, 0.97, -0.22), mats["red"], parent=robot, bevel=0.018, segments=2)
        box(f"ShoulderMount_{tag}", (0.12, 0.24, 0.28), (side * 0.60, 0.82, -0.25), mats["panel"], parent=robot, bevel=0.05, segments=3)
    # Backpack module + RGB LED strips on the upper back.
    box("Backpack", (0.86, 0.38, 0.28), (0.0, 0.98, -0.61), mats["beige"], parent=robot, bevel=0.13, segments=4)
    box("BackpackTop", (0.58, 0.10, 0.22), (0.0, 1.16, -0.58), mats["white"], parent=robot, bevel=0.04, segments=3)
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        box(
            f"BackpackLED_{tag}", (0.10, 0.22, 0.07), (side * 0.285, 1.00, -0.765),
            mats["led"], parent=robot, bevel=0.03, segments=3,
        )
    # Neck.
    cyl("Neck", 0.225, 0.18, (0.0, 1.10, -0.02), mats["dark"], parent=robot, axis="y", bevel=0.03)

    # ---------------- Head (local coords relative to Head pivot) ----------------
    # Square-ish head (front silhouette ~1:1) like the real Cozmo, not rectangular.
    head_shell = box("HeadShell", (1.08, 0.96, 1.0), (0.0, 0.42, 0.05), mats["white"], parent=head, bevel=0.24, segments=7)
    # The real Cozmo head narrows slightly toward the chin.
    taper_vertices_x(head_shell, -0.48, 0.48, 0.92, 1.01)
    # Big black visor shield on the front (rounded rectangle prism, almost square).
    rounded_slab_z(
        "Visor", 0.98, 0.72, 0.15, 0.15, (0.0, 0.42, 0.555),
        mats["glass"], parent=head, bevel=0.018, seg=9,
    )
    # Dynamic OLED plane is added by twin3d.js at local (0, 0.44, 0.636).
    # Slim chin trim at the bottom of the visor (no mouth: clean screen like the real Cozmo).
    rounded_slab_z(
        "ChinTrim", 0.46, 0.055, 0.025, 0.026, (0.0, 0.095, 0.632),
        mats["panel"], parent=head, bevel=0.006, seg=6,
    )
    # Top crest (warm beige like the reference) with red flanks and a cyan gem.
    box("HeadCrest", (0.42, 0.085, 0.78), (0.0, 0.89, 0.0), mats["beige"], parent=head, bevel=0.038, segments=4)
    box("HeadCrestTop", (0.16, 0.036, 0.60), (0.0, 0.942, -0.02), mats["white"], parent=head, bevel=0.015, segments=2)
    box("CrestGem", (0.14, 0.03, 0.14), (0.0, 0.938, 0.33), mats["cyan"], parent=head, bevel=0.02, segments=2, rot=(0.0, math.pi / 4, 0.0))
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        box(f"CrestTrim_{tag}", (0.045, 0.062, 0.72), (side * 0.225, 0.855, -0.01), mats["red"], parent=head, bevel=0.02, segments=2)
    # Rear red trim band + vents.
    box("HeadRearBand", (0.64, 0.07, 0.05), (0.0, 0.72, -0.455), mats["red"], parent=head, bevel=0.02, segments=2)
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        for vk, vy in enumerate((0.09, 0.15, 0.21)):
            box(
                f"HeadRearVent_{tag}_{vk}", (0.03, 0.026, 0.17),
                (side * 0.505, vy, -0.27), mats["chassis"], parent=head, bevel=0.008, segments=2,
            )

    # Red-ringed circular ear hubs on both sides of the head.
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        rounded_slab_x(
            f"EarShield_{tag}", 0.05, 0.66, 0.56, 0.21,
            (side * 0.542, 0.385, 0.04), mats["red"], parent=head, bevel=0.012,
        )
        cyl(
            f"EarDisc_{tag}", 0.21, 0.062, (side * 0.57, 0.385, 0.04),
            mats["white"], parent=head, axis="x", bevel=0.018, vertices=40,
        )
        cyl(
            f"EarInset_{tag}", 0.148, 0.024, (side * 0.601, 0.385, 0.04),
            mats["panel"], parent=head, axis="x", bevel=0.009, vertices=36,
        )
        cyl(
            f"EarRing_{tag}", 0.093, 0.018, (side * 0.612, 0.385, 0.04),
            mats["dark"], parent=head, axis="x", bevel=0.004, vertices=30,
        )
        cyl(
            f"EarCap_{tag}", 0.08, 0.028, (side * 0.618, 0.385, 0.04),
            mats["white"], parent=head, axis="x", bevel=0.011, vertices=30,
        )
        box(
            f"EarNotch_{tag}", (0.022, 0.026, 0.044),
            (side * 0.636, 0.472, 0.04), mats["dark"], parent=head, bevel=0.008, segments=2,
        )

    # ---------------- Lift: curved parallel linkage arms + wide U-shaped fork ----------------
    # Local coords relative to the rear shoulder pivot.
    FORK_Z = 1.02
    ARM_TILT = -0.25
    for side in (-1, 1):
        tag = "L" if side < 0 else "R"
        ax = side * 0.70
        # Two parallel linkage arms, each with a straight rear run + arched front run.
        for arm_name, y_rear, y_front in (("Upper", 0.03, 0.075), ("Lower", -0.19, -0.135)):
            box(f"LiftArm{arm_name}Rear_{tag}", (0.115, 0.105, 0.62), (ax, y_rear, 0.33), mats["white"], parent=lift, bevel=0.045, segments=4)
            box(f"LiftArm{arm_name}Front_{tag}", (0.115, 0.105, 0.48), (ax, y_front, 0.76), mats["white"], parent=lift, bevel=0.045, segments=4, rot=(ARM_TILT, 0.0, 0.0))
            box(f"LiftArm{arm_name}StripeRear_{tag}", (0.018, 0.04, 0.42), (side * 0.760, y_rear, 0.36), mats["beige"], parent=lift, bevel=0.010, segments=2)
            box(f"LiftArm{arm_name}StripeFront_{tag}", (0.018, 0.04, 0.34), (side * 0.760, y_front, 0.77), mats["beige"], parent=lift, bevel=0.010, segments=2, rot=(ARM_TILT, 0.0, 0.0))
            for vk, vz in enumerate((0.66, 0.72, 0.78)):
                box(f"LiftArm{arm_name}Vent_{tag}_{vk}", (0.016, 0.028, 0.030), (side * 0.761, y_front - (vz - 0.76) * 0.25, vz), mats["chassis"], parent=lift, bevel=0.005, segments=2)
        # Rear circular pivot caps (upper + lower).
        for pk, py in enumerate((0.03, -0.19)):
            cyl(f"LiftPivot_{tag}_{pk}", 0.102, 0.075, (side * 0.742, py, 0.015), mats["white"], parent=lift, axis="x", bevel=0.016, vertices=30)
            cyl(f"LiftPivotRing_{tag}_{pk}", 0.056, 0.014, (side * 0.783, py, 0.015), mats["dark"], parent=lift, axis="x", bevel=0.003, vertices=24)
            cyl(f"LiftPivotCap_{tag}_{pk}", 0.046, 0.020, (side * 0.788, py, 0.015), mats["beige"], parent=lift, axis="x", bevel=0.006, vertices=24)
        # Fork prongs: wide U frame like the real Cozmo.
        px = side * 0.62
        box(f"ForkProng_{tag}", (0.15, 0.56, 0.19), (px, -0.15, FORK_Z), mats["white"], parent=lift, bevel=0.05, segments=4)
        box(f"ForkProngTrim_{tag}", (0.016, 0.22, 0.11), (side * 0.698, -0.22, FORK_Z), mats["beige"], parent=lift, bevel=0.008, segments=2)
        box(f"ForkHinge_{tag}", (0.175, 0.10, 0.22), (side * 0.655, 0.10, FORK_Z - 0.01), mats["rubber"], parent=lift, bevel=0.03, segments=3)
        box(f"ForkHingeClip_{tag}", (0.095, 0.04, 0.12), (side * 0.60, 0.145, FORK_Z + 0.015), mats["rubber"], parent=lift, bevel=0.015, segments=2)
        # Inner shelf tab pointing into the fork opening.
        box(f"ForkTab_{tag}", (0.068, 0.13, 0.13), (side * 0.505, -0.22, FORK_Z + 0.01), mats["white"], parent=lift, bevel=0.03, segments=3)
        box(f"ForkPad_{tag}", (0.042, 0.115, 0.095), (side * 0.455, -0.22, FORK_Z + 0.01), mats["rubber"], parent=lift, bevel=0.016, segments=2)
    # Fork bottom crossbar + beige stripes like the reference.
    box("ForkBar", (1.46, 0.15, 0.19), (0.0, -0.36, FORK_Z), mats["white"], parent=lift, bevel=0.05, segments=4)
    box("ForkBarLip", (1.32, 0.05, 0.14), (0.0, -0.438, FORK_Z), mats["panel"], parent=lift, bevel=0.02, segments=2)
    for vk, vy in enumerate((-0.320, -0.350, -0.380)):
        box(f"ForkVent_{vk}", (0.30, 0.020, 0.018), (0.0, vy, FORK_Z + 0.099), mats["beige"], parent=lift, bevel=0.005, segments=2)
    for sx in (-0.46, 0.46):
        cyl(f"ForkBolt_{sx}", 0.024, 0.028, (sx, -0.315, FORK_Z + 0.102), mats["chassis"], parent=lift, axis="z", bevel=0.004, vertices=20)
    # Cube carried slot: twin3d.js places the cube at local (0, -0.058, 1.02).

    # ---------------- Cozmo cube (top-level, JS places it) ----------------
    cube = empty("Cube")
    box("CubeBody", (0.44, 0.44, 0.44), (0, 0, 0), mats["white"], parent=cube, bevel=0.085, segments=5)
    for side in (-1, 1):
        cyl(
            f"CubeSensor_{side}", 0.075, 0.025, (0, 0, side * 0.218),
            mats["dark"], parent=cube, axis="z", bevel=0.01,
        )
        colors = ("cube_blue", "cube_green", "cube_orange", "cube_pink")
        positions = [(-0.155, 0.155), (0.155, 0.155), (-0.155, -0.155), (0.155, -0.155)]
        for idx, (dx, dy) in enumerate(positions):
            sphere(
                f"CubeDot_{side}_{idx}", 0.032, (dx, dy, side * 0.212),
                mats[colors[idx]], parent=cube,
            )

    # ---------------- Charger (top-level, JS hides it when off dock) ----------------
    charger = empty("Charger")
    rounded_slab_y(
        "ChargerBase", 1.80, 1.68, 0.085, 0.16, (0.0, 0.0425, 0.0),
        mats["charger"], parent=charger, bevel=0.022, seg=8,
    )
    rounded_slab_y(
        "ChargerPlate", 1.32, 1.16, 0.03, 0.12, (0.0, 0.086, 0.03),
        mats["chassis"], parent=charger, bevel=0.012, seg=7,
    )
    for sx in (-0.27, 0.27):
        box(f"ChargerPad_{sx}", (0.16, 0.03, 0.34), (sx, 0.104, 0.26), mats["silver"], parent=charger, bevel=0.012, segments=2)
    box("ChargerLED", (0.62, 0.032, 0.045), (0.0, 0.095, 0.72), mats["charger_led"], parent=charger, bevel=0.012, segments=2)
    for sx in (-0.52, 0.52):
        box(f"ChargerFoot_{sx}", (0.22, 0.03, 0.12), (sx, 0.028, -0.80), mats["dark"], parent=charger, bevel=0.012, segments=2)

    # Export.
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=str(OUT),
        export_format="GLB",
        use_selection=False,
        export_apply=True,
        export_yup=True,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )
    print(f"Exported {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    build()
