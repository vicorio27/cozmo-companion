"""Build the 3D Cozmo twin model (.glb) headlessly with Blender.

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
    # Rotations are specified around viewer axes (used for cylinders mostly).
    if rot != (0.0, 0.0, 0.0):
        apply_viewer_rotation(obj, rot)
    return obj


def apply_viewer_rotation(obj: bpy.types.Object, rot: tuple[float, float, float]) -> None:
    """Set a rotation expressed in viewer axes (x right, y up, z front)."""
    rx, ry, rz = rot
    # Viewer Y = Blender Z, viewer Z = Blender -Y. For our used cases (wheels
    # around viewer X, cylinders around viewer X/Z), build via Euler conversion.
    from mathutils import Euler, Matrix

    m = Matrix.Rotation(rz, 4, "Y")  # viewer Z -> Blender -Y (sign handled below)
    m_z = Matrix.Rotation(-rz, 4, "Y")
    m_x = Matrix.Rotation(rx, 4, "X")
    m_y = Matrix.Rotation(ry, 4, "Z")
    mat = m_z @ m_x @ m_y
    obj.rotation_euler = mat.to_euler()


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
    # axis == 'y' stays along Blender Z = viewer Y.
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


def build() -> None:
    reset_scene()

    mats = {
        "white": make_mat("WhitePlastic", (0.91, 0.93, 0.96), roughness=0.28, metallic=0.03, clearcoat=0.55),
        "panel": make_mat("LightPanel", (0.70, 0.75, 0.83), roughness=0.42, metallic=0.2),
        "silver": make_mat("Silver", (0.76, 0.81, 0.88), roughness=0.3, metallic=0.65),
        "dark": make_mat("DarkMetal", (0.075, 0.10, 0.15), roughness=0.42, metallic=0.55),
        "rubber": make_mat("Rubber", (0.025, 0.03, 0.04), roughness=0.92, metallic=0.02),
        "glass": make_mat("FaceGlass", (0.004, 0.008, 0.016), roughness=0.1, metallic=0.0, clearcoat=1.0),
        "led": make_mat(
            "BackpackLED", (0.02, 0.04, 0.03), roughness=0.3, metallic=0.1,
            emission=(0.18, 0.8, 0.44), emission_strength=2.2,
        ),
        "charger_led": make_mat(
            "ChargerLED", (0.03, 0.08, 0.05), roughness=0.35, metallic=0.0,
            emission=(0.18, 0.8, 0.44), emission_strength=0.0,
        ),
        "cube_blue": make_mat("CubeBlue", (0.15, 0.45, 0.95), roughness=0.3, emission=(0.3, 0.64, 1.0), emission_strength=1.6),
        "cube_green": make_mat("CubeGreen", (0.15, 0.75, 0.4), roughness=0.3, emission=(0.18, 0.8, 0.44), emission_strength=1.6),
        "cube_orange": make_mat("CubeOrange", (0.95, 0.55, 0.15), roughness=0.3, emission=(1.0, 0.62, 0.26), emission_strength=1.6),
        "cube_pink": make_mat("CubePink", (0.9, 0.28, 0.7), roughness=0.3, emission=(1.0, 0.37, 0.82), emission_strength=1.6),
        "charger": make_mat("ChargerBody", (0.08, 0.11, 0.17), roughness=0.5, metallic=0.4),
    }

    # ---------------- Robot hierarchy ----------------
    robot = empty("RobotRoot")
    head = empty("Head", robot)
    head.location = T(0, 1.34, 0.0)
    lift = empty("Lift", robot)
    lift.location = T(0, 0.92, 0.36)

    # Tank treads (black rubber belt) + big hubs on the outer sides.
    for side in (-1, 1):
        box(
            f"Tread_{'L' if side < 0 else 'R'}",
            (0.38, 0.64, 1.30), (side * 0.72, 0.37, -0.02), mats["rubber"],
            parent=robot, bevel=0.17, segments=5,
        )
        for idx, wz in enumerate((-0.32, 0.30)):
            cyl(
                f"Tire_{side}_{idx}", 0.205, 0.055, (side * 0.925, 0.37, wz),
                mats["rubber"], parent=robot, axis="x", bevel=0.015,
            )
            cyl(
                f"Hub_{side}_{idx}", 0.158, 0.065, (side * 0.945, 0.37, wz),
                mats["panel"], parent=robot, axis="x", bevel=0.012,
            )
            cyl(
                f"HubCap_{side}_{idx}", 0.058, 0.08, (side * 0.958, 0.37, wz),
                mats["silver"], parent=robot, axis="x", bevel=0.01,
            )
        # Subtle rubber tread lugs along the bottom edge.
        for i in range(5):
            lz = -0.42 + i * 0.21
            box(
                f"Lug_{side}_{i}", (0.30, 0.035, 0.10), (side * 0.72, 0.055, lz),
                mats["rubber"], parent=robot, bevel=0.01, segments=2,
            )

    # Chassis / body.
    box("Underbody", (0.86, 0.20, 0.86), (0, 0.57, -0.02), mats["dark"], parent=robot, bevel=0.08, segments=3)
    box("Body", (1.08, 0.68, 1.06), (0, 0.86, -0.02), mats["white"], parent=robot, bevel=0.22, segments=6)
    box("ChestPanel", (0.72, 0.32, 0.12), (0, 0.84, 0.51), mats["panel"], parent=robot, bevel=0.08, segments=4)
    box("ChestRecess", (0.46, 0.20, 0.05), (0, 0.82, 0.565), mats["dark"], parent=robot, bevel=0.045, segments=3)
    # Small vents on the lower front.
    for sy in (-0.075, 0.0, 0.075):
        box(f"Vent_{sy}", (0.34, 0.032, 0.025), (0, 0.65 + sy, 0.512), mats["dark"], parent=robot, bevel=0.01, segments=2)
    # Rear pack / cap.
    box("BackPack", (0.86, 0.32, 0.36), (0, 1.05, -0.51), mats["panel"], parent=robot, bevel=0.12, segments=4)

    # Backpack RGB strips on the rear shoulders.
    for side in (-1, 1):
        box(
            f"BackpackLED_{'L' if side < 0 else 'R'}",
            (0.20, 0.075, 0.34), (side * 0.42, 1.18, -0.35), mats["led"],
            parent=robot, bevel=0.03, segments=3,
        )

    # Neck.
    cyl("Neck", 0.27, 0.26, (0, 1.28, -0.03), mats["dark"], parent=robot, axis="y", bevel=0.03)

    # ---------------- Head (local coords relative to Head pivot) ----------------
    box("HeadShell", (1.62, 1.10, 1.22), (0, 0.50, 0.02), mats["white"], parent=head, bevel=0.34, segments=7)
    for side in (-1, 1):
        cyl(
            f"EarRing_{side}", 0.18, 0.075, (side * 0.84, 0.33, 0.02),
            mats["dark"], parent=head, axis="x", bevel=0.018,
        )
        cyl(
            f"EarHub_{side}", 0.115, 0.09, (side * 0.857, 0.33, 0.02),
            mats["silver"], parent=head, axis="x", bevel=0.015,
        )
        cyl(
            f"EarCap_{side}", 0.045, 0.105, (side * 0.868, 0.33, 0.02),
            mats["panel"], parent=head, axis="x", bevel=0.01,
        )
    # Crown seam / rear cap.
    box("HeadCap", (0.74, 0.045, 0.64), (0, 1.06, -0.16), mats["panel"], parent=head, bevel=0.02, segments=3)
    # Glossy black face screen frame.
    box("FaceBezel", (1.34, 0.54, 0.12), (0, 0.57, 0.595), mats["glass"], parent=head, bevel=0.115, segments=5)
    # Dynamic OLED plane is added by twin3d.js at local (0, 0.57, 0.663).

    # ---------------- Lift fork (local coords relative to Lift pivot) ----------------
    box("LiftCross", (0.78, 0.16, 0.20), (0, 0.0, 0.08), mats["dark"], parent=lift, bevel=0.055, segments=3)
    for side in (-1, 1):
        box(
            f"LiftArm_{'L' if side < 0 else 'R'}",
            (0.14, 0.15, 0.62), (side * 0.34, -0.10, 0.39), mats["white"],
            parent=lift, bevel=0.06, segments=4,
        )
        box(
            f"LiftProng_{'L' if side < 0 else 'R'}",
            (0.12, 0.30, 0.14), (side * 0.34, -0.03, 0.68), mats["white"],
            parent=lift, bevel=0.045, segments=3,
        )
        box(
            f"LiftPad_{'L' if side < 0 else 'R'}",
            (0.065, 0.15, 0.11), (side * 0.268, 0.04, 0.68), mats["rubber"],
            parent=lift, bevel=0.02, segments=2,
        )
    box("LiftBar", (0.84, 0.12, 0.15), (0, -0.22, 0.68), mats["white"], parent=lift, bevel=0.05, segments=4)
    box("LiftBarTrim", (0.54, 0.045, 0.16), (0, -0.285, 0.68), mats["panel"], parent=lift, bevel=0.018, segments=2)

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
    box("ChargerBase", (2.12, 0.075, 1.95), (0, 0.037, 0.04), mats["charger"], parent=charger, bevel=0.085, segments=4)
    box("ChargerPlate", (1.32, 0.022, 1.10), (0, 0.085, 0.0), mats["dark"], parent=charger, bevel=0.03, segments=3)
    for sx in (-0.28, 0.28):
        box(f"ChargerPad_{sx}", (0.18, 0.018, 0.34), (sx, 0.101, 0.28), mats["silver"], parent=charger, bevel=0.015, segments=2)
    box("ChargerLED", (0.62, 0.03, 0.045), (0, 0.085, 0.94), mats["charger_led"], parent=charger, bevel=0.012, segments=2)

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
