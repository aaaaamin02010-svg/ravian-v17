"""Stage one isolated PNG impact card with Blender, without opening a project."""
import argparse
import json
import sys
from pathlib import Path

import bpy


def stage_card(source, release, fps, output):
    source = source.resolve()
    output = output.resolve()
    if (bpy.data.filepath or not bpy.app.background):
        raise ValueError("Run in a fresh Blender background process, not an existing project.")
    if output.suffix.lower() != ".blend" or output.exists() or not output.parent.is_dir():
        raise ValueError("Use a new .blend path in an existing scratch directory.")
    if source.suffix.lower() != ".png" or not source.is_file():
        raise ValueError("Supply one existing local PNG frame, not an atlas or remote URL.")
    if not (3 <= release <= 1_000_000 and 1 <= fps <= 120):
        raise ValueError("Release must be frame 3 or later, and FPS must be 1 to 120.")

    image = bpy.data.images.load(str(source), check_existing=False)
    if image.channels != 4 or min(image.size) < 1:
        raise ValueError("PNG must load with an alpha channel.")
    ratio = image.size[0] / image.size[1]

    scene = bpy.data.scenes.new("Impact card scratch")
    bpy.context.window.scene = scene
    scene.render.fps = fps
    scene.render.fps_base = 1
    scene.frame_end = max(scene.frame_end, release + 1)
    mesh = bpy.data.meshes.new("Impact card plane")
    mesh.from_pydata([(-ratio/2, -.5, 0), (ratio/2, -.5, 0), (ratio/2, .5, 0), (-ratio/2, .5, 0)], [], [(0,1,2,3)])
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for i, xy in enumerate(((0,0), (1,0), (1,1), (0,1))):
        uv.data[i].uv = xy

    obj = bpy.data.objects.new("Appendable impact card", mesh)
    scene.collection.objects.link(obj)
    mat = bpy.data.materials.new("Localized impact PNG")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "CLIP"
    texture.location = (-660, 150)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    clear.location = (-410, 70)
    glow = nodes.new("ShaderNodeEmission")
    glow.location = (-410, -80)
    mix = nodes.new("ShaderNodeMixShader")
    mix.location = (-120, 130)
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (120, 130)
    links = mat.node_tree.links
    gate = nodes.new("ShaderNodeValue")
    gate.name = "Impact Gate"
    gate.location = (-650, -175)
    mask = nodes.new("ShaderNodeMath")
    mask.operation = "MULTIPLY"
    mask.location = (-350, 240)
    links.new(texture.outputs["Alpha"], mask.inputs[0])
    links.new(gate.outputs[0], mask.inputs[1])
    links.new(mask.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(texture.outputs["Color"], glow.inputs["Color"])
    links.new(glow.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    mesh.materials.append(mat)

    socket = gate.outputs[0]
    for frame, opacity in [(release-2, 0.0), (release-1, 1.0), (release, 0.0)]:
        socket.default_value = opacity
        socket.keyframe_insert(data_path="default_value", frame=frame)
    action = mat.node_tree.animation_data.action
    if getattr(action, "layers", None) and len(action.layers):
        channels = [channel for layer in action.layers for strip in layer.strips
                    for bag in strip.channelbags for channel in bag.fcurves
                    if bag.slot_handle == mat.node_tree.animation_data.action_slot.handle]
    else:
        channels = list(action.fcurves)
    if len(channels) != 1:
        raise RuntimeError("Expected exactly one isolated accent curve.")
    for key in channels[0].keyframe_points:
        key.interpolation = "CONSTANT"

    actual = []
    for f, sub in ((release-2,0), (release-2,.5), (release-1,0),
                   (release-1,.5), (release,0), (release+1,0)):
        scene.frame_set(f, subframe=sub)
        actual.append([f+sub, socket.default_value])
    if [v for _,v in actual] != [0,0,1,1,0,0]:
        raise RuntimeError(f"Opacity gate failed in Blender: {actual}")
    # Save with the active card visible for inspecting the file; no rendering.
    scene.frame_set(release - 1)
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    bpy.ops.wm.save_as_mainfile(filepath=str(output), relative_remap=False)
    return {"blender": bpy.app.version_string, "scene": scene.name, "card": obj.name,
            "fps": fps, "release_frame": release, "image_size": list(image.size),
            "opacity_gate_frame_value": actual, "rendered": False,
            "image_packed": image.packed_file is not None, "output": output.name}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",type=Path,required=True)
    p.add_argument("--release",type=int,required=True)
    p.add_argument("--fps",type=int,required=True)
    p.add_argument("--output",type=Path,required=True)
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    result = stage_card(a.image, a.release, a.fps, a.output)
    print("RAD_CARD_RESULT " + json.dumps(result))


if __name__ == "__main__":
    main()
