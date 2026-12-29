"""Project an editable Blender rig into its own rendered video; never fit source footage."""
import argparse
from collections import defaultdict
import hashlib,json,math,sys
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

def need(ok,msg):
    if not ok:raise ValueError(msg)

def finite(x):return type(x) in (int,float) and math.isfinite(x)
def integer(x):return type(x) is int

def read(x):return json.loads(Path(x).read_text(encoding="utf-8-sig"))

def hashfile(x):
    h=hashlib.sha256()
    with Path(x).open("rb") as f:
        for block in iter(lambda:f.read(1<<20),b""):h.update(block)
    return h.hexdigest()

def xyz(x):
    need(isinstance(x,list) and len(x)==3 and all(finite(v) for v in x),"anchor needs three finite local coordinates")
    return Vector(x)

def world(scene,dep,spec):
    ob=scene.objects[spec["object"]].evaluated_get(dep)
    point=xyz(spec.get("local",[0,0,0]))
    if spec.get("bone"):point=ob.pose.bones[spec["bone"]].matrix@point
    return ob.matrix_world@point

def screen(scene,dep,camera,point,dims,owners):
    base=camera.matrix_world.translation
    forward=(camera.matrix_world.to_3x3()@Vector((0,0,-1))).normalized()
    distance=(point-base).dot(forward)
    data=camera.data
    if not data.clip_start<distance<data.clip_end:return None,"behind_or_clipped",None
    n=world_to_camera_view(scene,camera,point)
    xy=[float(n.x*dims[0]),float((1-n.y)*dims[1])]
    if not 0<=xy[0]<dims[0] or not 0<=xy[1]<dims[1]:return xy,"outside_canvas",None
    if not owners:return xy,"visibility_unchecked",None
    if data.type=="ORTHO":
        q=point-forward*(distance-data.clip_start)
        direction=forward
    else:
        direction=(point-base).normalized()
        q=base+direction*(data.clip_start/direction.dot(forward))
    remaining=(point-q).length
    hit,loc,_,_,ob,_=scene.ray_cast(dep,q,direction,distance=remaining+1e-5)
    if not hit:return xy,"no_blocker",None
    if ob.name in owners or (ob.original and ob.original.name in owners):
        # The declared anchor surface may lie inside the owner's volume; no certainty from this ray alone.
        return xy,"owner_surface",ob.name
    return xy,"geometric_blocker",ob.name

def export(scene,manifest,binding,anchor_cfg,review=None,*,fresh_open=False):
    need(manifest.get("schema")==2 and binding.get("schema")==1,"expected v2 pairing manifest and v1 binding")
    path=Path(bpy.data.filepath)
    need(path.is_file() and (fresh_open or not bpy.data.is_dirty),"use the saved, unmodified rendered Blender scene")
    need(hashfile(path)==binding["blend_sha256"],"camera/rig snapshot does not match the render binding")
    identity=manifest["candidate_sha256"]
    need(identity==binding.get("candidate_media_sha256"),"candidate video does not match render binding")
    need(binding.get("scene")==scene.name,"render binding names a different Blender scene")
    need(binding.get("mapping")=="explicit_frame_export" and binding.get("canvas_transform")=="native_full_frame",
         "need the render job's actual frame mapping on the native full-frame canvas")
    need(isinstance(binding.get("provenance"),str) and binding["provenance"].strip(),"document how the frame mapping was obtained")
    need(type(anchor_cfg.get("shots")) is dict and bool(anchor_cfg["shots"]),"supply explicit anchor maps per shot")
    r=scene.render
    dims=[r.resolution_x*r.resolution_percentage//100,r.resolution_y*r.resolution_percentage//100]
    need(dims==manifest.get("canvas_px")==binding.get("canvas_px"),"render canvas or scaling differs from measured media")
    need(not r.use_border and abs(r.pixel_aspect_x-r.pixel_aspect_y)<1e-6 and r.use_multiview==False,
         "border/crop/stereo/pixel aspect needs an explicit unsupported image transform")
    need(r.frame_map_old==r.frame_map_new,"scene time remapping is unsupported")
    editor=scene.sequence_editor
    strips=(getattr(editor,"strips",None) if editor is not None else None)
    if editor is not None and strips is None:
        strips=getattr(editor,"sequences",None)
    need(not strips,"VSE assembly cannot be assumed to be the evaluated scene")
    need(not getattr(r,"use_motion_blur",False),"candidate snapshot is motion-blurred; use a separate no-blur diagnostic render and review the final media")
    compositor=getattr(scene,"compositing_node_group",None)
    if compositor is None:compositor=getattr(scene,"node_tree",None)
    need(not (compositor and len(compositor.nodes) and getattr(r,"use_compositing",False)
              and not binding.get("compositor_geometry_reviewed",False)),
         "verify compositor leaves geometry and framing unchanged before making a native canvas binding")
    states={}
    if review:
        need(review.get("media_sha256")==identity,"approval was for different media")
        for d in review["rows"]:
            k=(d["shot"],d["frame"],d["id"])
            need(k not in states and d.get("state") in ("visible","occluded","inferred"),"duplicate or invalid candidate visibility review")
            states[k]=d["state"]
    slots={}
    for row in binding["frames"]:
        idx=row["candidate_frame"]
        need(integer(idx) and idx>=0 and idx not in slots and integer(row["candidate_pts_ns"]),"missing or duplicate candidate frame binding")
        need(finite(row["scene_frame"]) and scene.frame_start<=row["scene_frame"]<=scene.frame_end,"bound scene frame outside render range")
        need(isinstance(row["camera"],str) and bool(row["camera"]),"missing bound camera")
        slots[idx]=row
    bound_frames=[slots[i]["scene_frame"] for i in sorted(slots)]
    need(all(v>u for u,v in zip(bound_frames,bound_frames[1:])),"binding repeats or reverses a scene frame; review holds or retimed exports manually")
    initial=(scene.frame_current,scene.frame_subframe)
    labels=[];previews=[];expected=set()
    for shot in manifest["shots"]:
        need(shot["id"] in anchor_cfg["shots"],f"missing anchor map for shot {shot['id']}")
    try:
        for shot in manifest["shots"]:
            specs=anchor_cfg["shots"][shot["id"]]
            need(isinstance(specs,dict) and specs and "*" not in specs,"empty or reserved anchor map")
            for sample in shot["pairs"]:
                idx=sample["candidate_frame"]
                if idx is None:continue
                need(idx in slots,f"missing actual export mapping for F{idx}")
                row=slots[idx]
                need(row["candidate_pts_ns"]==sample["candidate_ns"],f"timestamp mismatch on candidate F{idx}")
                f=row["scene_frame"]; k=math.floor(f)
                scene.frame_set(k,subframe=f-k)
                dep=bpy.context.evaluated_depsgraph_get()
                need(scene.camera and scene.camera.name==row["camera"],f"active camera/cut mismatch for candidate F{idx}")
                camera=scene.camera.evaluated_get(dep)
                need(camera.data.type in ("PERSP","ORTHO"),"unsupported camera projection type")
                previews.append(dict(shot=shot["id"],candidate_frame=idx,candidate_pts_ns=row["candidate_pts_ns"],
                                     scene_frame=f,camera=camera.name))
                for key,spec in specs.items():
                    k=(shot["id"],idx,key);expected.add(k)
                    xyz_world=world(scene,dep,spec)
                    xy,geom,blocker=screen(scene,dep,camera,xyz_world,dims,set(spec.get("owner_objects",[])))
                    state=states.get(k,"inferred")
                    if xy is None or geom=="outside_canvas":
                        need(state!="visible",f"review marks a clipped/out-of-frame point visible: F{idx}/{key}")
                        state="occluded"
                    # Geometric blocker is advisory: transparent FX can occlude a ray but not the pixel.
                    labels.append(dict(shot=shot["id"],frame=idx,id=key,state=state,xy=xy,
                                       scene_frame=f,camera=camera.name,geometry_hint=geom,blocker=blocker))
    finally:
        scene.frame_set(initial[0],subframe=initial[1])
    need(not (set(states)-expected),"visibility review references unpaired or unknown anchors")
    return {"media_sha256":identity,"blend_sha256":binding["blend_sha256"],"canvas_px":dims,"rows":labels,
            "frame_binding":previews,"manually_reviewed_count":len(states),
            "scope":"Candidate projections only. Inferred points do not score as visible; manually verify at actual output PNGs. Ray hints are not image visibility."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pairs");p.add_argument("render_binding");p.add_argument("anchors")
    p.add_argument("--visibility-review");p.add_argument("--out",required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out=Path(a.out)
    need(not out.exists() and out.parent.is_dir(),"use a new output in an existing folder")
    need(bpy.app.background,"run as a standalone background Blender command, not in a live scene")
    scene_path=Path(bpy.data.filepath).resolve()
    need(scene_path.is_file(),"open the exact saved candidate scene first")
    # Some versions may mark a fresh load dirty (file migration/defaults). Reopen here rather than trusting current session state.
    bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False,use_scripts=False)
    r=export(bpy.context.scene,read(a.pairs),read(a.render_binding),read(a.anchors),read(a.visibility_review) if a.visibility_review else None,fresh_open=True)
    with out.open("x",encoding="utf-8") as h:json.dump(r,h,indent=2,allow_nan=False)
    print(f"Projected {len(r['rows'])} candidate anchors; {r['manually_reviewed_count']} visibility reviews attached. Scene unchanged.")

if __name__=="__main__":main()

