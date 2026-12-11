"""Build the Socrates-like talking head with Blender + MPFB (run inside Blender, not the demo's Python).

    BLENDER_USER_RESOURCES=~/VideoAvatar_tools/blender_user \
      ~/Applications/Blender.app/Contents/MacOS/Blender --background \
      --python face/build_socrates.py -- --out web/avatars/socrates.glb \
      [--preview preview.png] [--blend socrates.blend]

The steps follow TalkingHead's own guide for MPFB avatars (blender/MPFB/MPFB.md in TalkingHead
v1.8.2): a MakeHuman base mesh with TalkingHead's Mixamo-compatible rig, Meta (Oculus) visemes and
ARKit face units baked as shape keys, alpha-clipped hair materials, then a binary glTF export. The
face is a generic older man styled after the ancient descriptions of Socrates (snub nose, wide
nostrils, prominent eyes, thick lips, bald crown, full beard); it is not a likeness of any real
person or of a particular bust. Every asset used carries an open licence in its own file or
repository: CC0 (MakeHuman system assets; the Viking beard and moustache from Bodyparts 05) or MIT
(TalkingHead's rig and add-on; the 67 viseme and face-unit targets, which are byte-identical to the
copies in TalkingHead's repository). README "Face" lists them.

Look (2026-12-07 UTC, README "Face", "Look"): the beard, moustache and eyebrows are greyed with their
darkest strands softened (BEARD_GREY, EYEBROW_GREY, HAIR_CONTRAST), and the skin texture is tinted
slightly warmer and made less glossy (SKIN_TINT, SKIN_ROUGHNESS). The lighting is set in web/face.js.

Realism (2026-12-07 UTC, README "Face", "Realism"): the skin texture is kept at full size and a normal map
derived from its fine detail gives the face its wrinkles and pores (SKIN_IMAGE, DETAIL_RADIUS, DETAIL_SLOPE);
the shadows are set in web/face.js (addShadows).
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import os
import sys
from pathlib import Path

import bpy  # type: ignore[import-not-found]
import numpy as np  # Blender's own numpy

MPFB = "bl_ext.user_default.mpfb"
services = importlib.import_module(MPFB + ".services")
HumanService = services.HumanService
ObjectService = services.ObjectService
ExportService = services.ExportService
FaceService = services.FaceService
TargetService = services.TargetService

TH_ADDON = Path(os.path.expanduser("~/VideoAvatar_tools/downloads/th_blender/talkinghead-addon.py"))

# CC0 in both the pack listing and the files' own headers. (The denser "Sigmund" beard in the
# same pack is listed as CC0 but its file header says AGPL3, so it is not used.)
BEARD = "rehmanpolanski_beard_viking.mhclo"
MOUSTACHE = "rehmanpolanski_moustache_viking.mhclo"
BEARD_GREY = 0.42  # target mean brightness (sRGB values, 0..1) of the greyed beard texture (the asset is brown)
EYEBROW_GREY = 0.34  # the same for the eyebrows (the asset is near black; added 2026-12-07 UTC)
HAIR_CONTRAST = 0.6  # strand brightness is pulled towards the mean (1 = as drawn): fewer near-black strands
# Multiplies the pale skin texture (sRGB): slightly warmer (2026-12-07 UTC; a first 0.90, 0.78, 0.70 looked orange).
SKIN_TINT = (0.97, 0.92, 0.88)
SKIN_ROUGHNESS = 0.68  # was 0.5 (the exporter default): less of a plastic sheen
# Skin detail (2026-12-07 UTC): the skin texture is a photograph with wrinkles and pores but no relief map,
# so the face rendered smooth. A normal map is derived from the texture itself: its fine light-dark detail
# (the texture minus a blur of DETAIL_RADIUS pixels) is read as height, dark = deeper.
SKIN_IMAGE = "old_lightskinned_male_diffuse"  # kept at SKIN_MAX_TEXTURE: most of its detail is the face
SKIN_MAX_TEXTURE = 2048
DETAIL_RADIUS = 6  # pixels at 2048: keeps pores and wrinkles, drops shading and colour areas
DETAIL_SLOPE = 0.35  # surface tilt per standard deviation of detail per pixel
SHIRT = "male_casualsuit02.mhclo"  # round neck, long sleeves: read as a plain tunic once tinted
ROBE_COLOR = (0.26, 0.20, 0.13, 1.0)  # undyed wool

HUMAN = {
    "name": "Socrates",
    "phenotype": {
        "gender": 1.0,
        "age": 0.875,  # MakeHuman: 0.5 = 25 years, 1.0 = 90 years
        "muscle": 0.45,
        "weight": 0.62,
        "proportions": 0.4,
        "height": 0.4,
        "cupsize": 0.5,
        "firmness": 0.5,
        "race": {"caucasian": 0.8, "african": 0.1, "asian": 0.1},
    },
    "rig": "custom.talkinghead",
    "eyes": "high-poly.mhclo",
    "eyebrows": "eyebrow002.mhclo",
    "eyelashes": "eyelashes02.mhclo",
    "teeth": "teeth_base.mhclo",
    "tongue": "tongue01.mhclo",
    "hair": "",
    "proxy": "",
    "clothes": [BEARD, MOUSTACHE, SHIRT],
    "skin_mhmat": "old_caucasian_male.mhmat",
    "skin_material_type": "GAMEENGINE",
    "eyes_material_type": "GAMEENGINE",
    "clothes_material_type": "GAMEENGINE",
    "targets": [
        # Snub, wide nose with flared nostrils (Theaetetus 143e; Xenophon, Symposium 5.6)
        {"target": "nose-scale-horiz-incr", "value": 0.55},
        {"target": "nose-flaring-incr", "value": 0.8},
        {"target": "nose-nostrils-width-incr", "value": 0.6},
        {"target": "nose-point-up", "value": 0.55},
        {"target": "nose-curve-concave", "value": 0.6},
        {"target": "nose-scale-vert-decr", "value": 0.3},
        {"target": "nose-hump-decr", "value": 0.5},
        {"target": "nose-point-width-incr", "value": 0.6},
        # Prominent, open eyes (the age macro makes the upper lids heavy; TalkingHead's glances
        # down and blinks then close them, so the lids are opened here)
        {"target": "l-eye-scale-incr", "value": 0.25},
        {"target": "r-eye-scale-incr", "value": 0.25},
        {"target": "l-eye-height1-incr", "value": 0.6},
        {"target": "r-eye-height1-incr", "value": 0.6},
        {"target": "l-eye-height2-incr", "value": 0.6},
        {"target": "r-eye-height2-incr", "value": 0.6},
        {"target": "l-eye-eyefold-up", "value": 0.5},
        {"target": "r-eye-eyefold-up", "value": 0.5},
        # Thick lips, broad face, high bald forehead
        {"target": "mouth-lowerlip-volume-incr", "value": 0.5},
        {"target": "mouth-upperlip-volume-incr", "value": 0.4},
        {"target": "head-fat-incr", "value": 0.3},
        {"target": "head-round", "value": 0.4},
        {"target": "forehead-scale-vert-incr", "value": 0.3},
        {"target": "l-cheek-volume-incr", "value": 0.3},
        {"target": "r-cheek-volume-incr", "value": 0.3},
    ],
}


def load_talkinghead_addon():
    spec = importlib.util.spec_from_file_location("talkinghead_addon", TH_ADDON)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build() -> tuple[object, object]:
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = 0  # the export bakes the base resolution
    basemesh = HumanService.deserialize_from_dict(HUMAN, settings)
    rig = basemesh.parent
    assert rig is not None and rig.type == "ARMATURE", "TalkingHead rig was not added"
    for obj in ObjectService.find_all_objects_of_type_amongst_nearest_relatives(basemesh, "Clothes"):
        if "casualsuit" in obj.name.lower():
            for slot in obj.material_slots:
                tint_material(slot.material, ROBE_COLOR)
    return basemesh, rig


def tint_material(material, color) -> None:
    """Replace the base colour texture with a flat colour (a plain wool tunic)."""
    if material is None or not material.use_nodes:
        return
    for node in material.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            base = node.inputs["Base Color"]
            for link in list(base.links):
                material.node_tree.links.remove(link)
            base.default_value = color
            node.inputs["Roughness"].default_value = 0.9


CLIPPED = ("eyebrow", "eyelash", "beard", "moustache", "high-poly")  # hair cards and the clear cornea shell: alpha clip
MAX_TEXTURE = 1024  # the page is a portrait; 4K skin maps only make the file slower to load


def export_copy(basemesh):
    """MPFB's "export copy" with the settings TalkingHead's guide asks for."""
    copy = ExportService.create_character_copy(basemesh, name_suffix="_export", place_in_collection=None)
    new_basemesh = ObjectService.find_object_of_type_amongst_nearest_relatives(copy, "Basemesh")
    TargetService.bake_targets(new_basemesh)
    FaceService.load_targets(
        new_basemesh, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True
    )
    FaceService.interpolate_targets(new_basemesh)
    ExportService.bake_modifiers_remove_helpers(
        new_basemesh, bake_masks=True, bake_subdiv=True, remove_helpers=True, also_proxy=True
    )
    rig = new_basemesh.parent
    return new_basemesh, rig


def fix_materials(objects) -> None:
    for obj in objects:
        if obj.type != "MESH":
            continue
        clipped = any(word in obj.name.lower() for word in CLIPPED)
        for slot in obj.material_slots:
            material = slot.material
            if material is None:
                continue
            nodes, links = material.node_tree.nodes, material.node_tree.links
            for bsdf in [n for n in nodes if n.type == "BSDF_PRINCIPLED"]:
                alpha = bsdf.inputs["Alpha"]
                if not alpha.links:
                    continue
                if clipped:
                    source = alpha.links[0].from_socket
                    math = nodes.new("ShaderNodeMath")
                    math.operation = "GREATER_THAN"
                    math.inputs[1].default_value = 0.5
                    links.remove(alpha.links[0])
                    links.new(source, math.inputs[0])
                    links.new(math.outputs[0], alpha)
                else:
                    links.remove(alpha.links[0])
                    alpha.default_value = 1.0


def all_nodes(tree):
    """The nodes of a material tree, including those inside node groups."""
    for node in tree.nodes:
        yield node
        if node.type == "GROUP" and node.node_tree is not None:
            yield from all_nodes(node.node_tree)


def tint_skin(objects) -> None:
    """Warm the skin texture (alpha kept) and make the skin less glossy."""
    done = set()
    for obj in objects:
        if obj.type != "MESH" or ".body" not in obj.name.lower():  # "Socrates.body_export" at export
            continue
        for slot in obj.material_slots:
            if slot.material is None:
                continue
            for node in all_nodes(slot.material.node_tree):  # MPFB's skin material keeps its nodes in a group
                if node.type == "BSDF_PRINCIPLED" and not node.inputs["Roughness"].links:
                    node.inputs["Roughness"].default_value = SKIN_ROUGHNESS
                image = getattr(node, "image", None)
                if node.type != "TEX_IMAGE" or image is None or image.name in done:
                    continue
                if image.colorspace_settings.name != "sRGB":
                    continue
                px = pixels(image)
                px[:, :, :3] *= np.array(SKIN_TINT, dtype=np.float32)
                image.pixels.foreach_set(px.ravel())
                image.update()
                done.add(image.name)


def pixels(image):
    """An image's pixels as a (height, width, 4) float32 array, bottom row first (Blender's order)."""
    px = np.empty(image.size[0] * image.size[1] * 4, dtype=np.float32)
    image.pixels.foreach_get(px)
    return px.reshape(image.size[1], image.size[0], 4)


def blur(a, r):
    """Three box blurs of radius r along both axes (close to a Gaussian), edges repeated."""
    for axis in (0, 1, 0, 1, 0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r + 1, r)
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
        hi = np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)
        a = ((hi - lo) / (2 * r + 1)).astype(np.float32)
    return a


def skin_normal_map(image):
    """A tangent-space normal map (glTF: +X right, +Y up the texture) from the skin texture's fine detail."""
    px = pixels(image)
    lum = 0.2126 * px[:, :, 0] + 0.7152 * px[:, :, 1] + 0.0722 * px[:, :, 2]
    detail = lum - blur(lum, DETAIL_RADIUS)
    detail /= float(detail.std()) or 1.0
    height = np.clip(detail, -3.0, 3.0)
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) / 2
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) / 2  # rows run up the texture
    n = np.stack([-DETAIL_SLOPE * dx, -DETAIL_SLOPE * dy, np.ones_like(dx)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    out = bpy.data.images.new(SKIN_IMAGE + "_normal", image.size[0], image.size[1], alpha=False)
    out.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([(n + 1) / 2, np.ones_like(dx)[..., None]], axis=-1).astype(np.float32)
    out.pixels.foreach_set(rgba.ravel())
    out.pack()
    return out


def add_skin_detail(objects) -> None:
    """Connect the derived normal map to the skin material (exported as the glTF normalTexture)."""
    for obj in objects:
        if obj.type != "MESH" or ".body" not in obj.name.lower():
            continue
        for slot in obj.material_slots:
            tree = slot.material.node_tree if slot.material else None
            bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if tree else None
            diffuse = bsdf.inputs["Base Color"].links[0].from_node if bsdf and bsdf.inputs["Base Color"].links else None
            if diffuse is None or diffuse.type != "TEX_IMAGE" or not diffuse.image.name.startswith(SKIN_IMAGE):
                continue
            tex = tree.nodes.new("ShaderNodeTexImage")
            tex.image = skin_normal_map(diffuse.image)
            normal = tree.nodes.new("ShaderNodeNormalMap")
            tree.links.new(tex.outputs["Color"], normal.inputs["Color"])
            tree.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
            print("SKIN DETAIL", obj.name, slot.material.name, tex.image.size[:])


def grey_beard(objects) -> None:
    """Turn the beard, moustache and eyebrow textures grey (alpha kept), for an old man's hair."""
    done = set()
    for obj in objects:
        name = obj.name.lower()
        if obj.type != "MESH" or not any(w in name for w in ("beard", "moustache", "eyebrow")):
            continue
        target = EYEBROW_GREY if "eyebrow" in name else BEARD_GREY
        for slot in obj.material_slots:
            for node in slot.material.node_tree.nodes if slot.material else []:
                image = getattr(node, "image", None)
                if node.type != "TEX_IMAGE" or image is None or image.name in done:
                    continue
                if image.colorspace_settings.name != "sRGB":
                    continue  # normal and other data maps stay as they are
                px = list(image.pixels)
                lum = [0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2] for i in range(0, len(px), 4)]
                seen = [v for k, v in enumerate(lum) if px[4 * k + 3] > 0.5]  # hair, not the clear gaps
                mean = sum(seen) / max(1, len(seen)) or 1.0
                for k, i in enumerate(range(0, len(px), 4)):
                    v = min(1.0, (lum[k] / mean) ** HAIR_CONTRAST * target)
                    px[i], px[i + 1], px[i + 2] = v, v * 0.98, v * 0.95
                image.pixels = px
                image.update()
                done.add(image.name)


def shrink_images() -> None:
    for image in bpy.data.images:
        limit = SKIN_MAX_TEXTURE if image.name.startswith(SKIN_IMAGE) else MAX_TEXTURE
        if image.size[0] > limit or image.size[1] > limit:
            factor = limit / max(image.size)
            image.scale(max(1, int(image.size[0] * factor)), max(1, int(image.size[1] * factor)))


def export_glb(basemesh, rig, out: Path) -> None:
    addon = load_talkinghead_addon()
    for obj in list(bpy.data.objects):  # keep only the export copy
        if obj is not rig and obj.parent is not rig and obj is not basemesh:
            bpy.data.objects.remove(obj, do_unlink=True)
    rig.name = "Armature"  # TalkingHead's default modelRoot
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    addon.scale_character([rig])
    addon.fix_bone_axes([rig], addon.BONE_AXES_DATA_A)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    fix_materials(bpy.data.objects)
    shrink_images()
    grey_beard(bpy.data.objects)
    tint_skin(bpy.data.objects)
    add_skin_detail(bpy.data.objects)
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out),
        export_format="GLB",
        use_selection=True,
        export_animations=False,
        export_morph=True,
        export_morph_normal=False,
        export_try_sparse_sk=True,
        export_image_format="WEBP",
        export_image_quality=85,
        export_yup=True,
        export_apply=False,
        export_skins=True,
    )
    keys = sorted(basemesh.data.shape_keys.key_blocks.keys()) if basemesh.data.shape_keys else []
    print("SHAPE KEYS", len(keys), keys)


def preview(path: Path, basemesh) -> None:
    """A still of head and shoulders, for checking the look (not used by the page)."""
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = 720, 900
    scene.view_settings.view_transform = "AgX"
    top = max((basemesh.matrix_world @ v.co).z for v in basemesh.data.vertices)
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 85
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.22, -1.45, top - 0.2)
    cam.rotation_euler = (math.radians(90), 0, math.radians(9))
    scene.camera = cam
    target = bpy.data.objects.new("Target", None)
    target.location = (0, 0, top - 0.2)
    scene.collection.objects.link(target)
    lights = (((1.2, -1.6, top + 0.4), 120), ((-1.4, -1.2, top), 50), ((0, 1.5, top + 0.6), 80))
    for i, (loc, energy) in enumerate(lights):
        light = bpy.data.lights.new(f"L{i}", "AREA")
        light.energy = energy
        light.size = 1.5
        obj = bpy.data.objects.new(f"L{i}", light)
        obj.location = loc
        obj.constraints.new("TRACK_TO").target = target
        scene.collection.objects.link(obj)
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.color = (0.03, 0.03, 0.035)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    p.add_argument("--preview", type=Path)
    p.add_argument("--blend", type=Path)
    a = p.parse_args(argv)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    basemesh, rig = build()
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend))
    if a.preview:
        preview(a.preview, basemesh)
    print("BUILD OK", basemesh.name, rig.name, len(rig.data.bones), "bones")
    if a.out:
        new_basemesh, new_rig = export_copy(basemesh)
        export_glb(new_basemesh, new_rig, a.out)
        print("EXPORT OK", a.out, a.out.stat().st_size, "bytes")


main()
