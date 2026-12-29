"""Read-only measurements of evaluated Blender rigs, feet, markers and cameras."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector

def finite(v):
    return type(v) in (int,float) and math.isfinite(v)

def set_frame(s,f):
    i=math.floor(f); s.frame_set(i,subframe=f-i)
    return bpy.context.evaluated_depsgraph_get()

def point_ref(scene,dep,d):
    ob=scene.objects[d["object"]].evaluated_get(dep)
    point=Vector(d.get("local",[0,0,0]))
    if d.get("bone"):
        bone=ob.pose.bones[d["bone"]]
        point=bone.matrix @ point
    return ob.matrix_world @ point

def samples(a,b,pace):
    if not all(finite(x) for x in (a,b,pace)) or b<a or pace<=0 or (b-a)/pace>12000:
        raise ValueError("invalid frame interval")
    seq=[a+i*pace for i in range(math.floor((b-a)/pace)+1)]
    if abs(seq[-1]-b)>1e-8:seq.append(b)
    return seq

def audit(scene,cfg):
    initial=(scene.frame_current,scene.frame_subframe)
    origin=Vector(cfg.get("floor_origin",[0,0,0]));n=Vector(cfg.get("floor_normal",[0,0,1]))
    if n.length<1e-9:raise ValueError("floor normal is zero")
    n.normalize()
    if not all(finite(x) for x in (*origin,*n)):raise ValueError("invalid floor plane")
    fps=scene.render.fps/scene.render.fps_base
    result=dict(fps=fps,frame_range=[scene.frame_start,scene.frame_end],
                camera_markers=[dict(frame=m.frame,camera=m.camera.name) for m in scene.timeline_markers if m.camera],
                contacts=[],joins=[],markers=[],status="no_checks")
    def tol(data,key,default):
        value=data.get(key,default)
        if not finite(value) or value<0:raise ValueError(f"invalid {key}")
        return value
    def worst(rows,key):
        f,v=max(((r["frame"],r[key]) for r in rows),key=lambda a:a[1]);return dict(frame=f,value=v)
    try:
        for c in cfg.get("contacts",[]):
            first,last=c["range"]; pace=c.get("step",.5); anchor_origin=None; rows=[]
            for f in samples(first,last,pace):
                dep=set_frame(scene,f)
                o=scene.objects[c["mesh"]].evaluated_get(dep)
                geom=o.to_mesh()
                try:
                    if not geom or not len(geom.vertices):raise ValueError("contact object has no evaluated mesh")
                    minimum=min((o.matrix_world @ v.co-origin).dot(n) for v in geom.vertices)
                finally:o.to_mesh_clear()
                a=point_ref(scene,dep,c["support"])
                if anchor_origin is None:anchor_origin=a.copy()
                d=a-anchor_origin;planar=(d-n*d.dot(n)).length
                rows.append(dict(frame=f,penetration=max(0,-minimum),hover=max(0,minimum),
                                 support_slide=planar,support_height=abs((a-origin).dot(n))))
            # 'support' should be the *same material point* through one planted run; split intentional pivots.
            thresholds={p:tol(c,p,default) for p,default in [("penetration",.02),("hover",.02),("support_slide",.04),("support_height",.04)]}
            result["contacts"].append(dict(label=c["label"],range=[first,last],samples=len(rows),
                                           thresholds=thresholds,worst={key:worst(rows,key) for key in thresholds},
                                           failed_samples=sum(any(r[k]>thresholds[k] for k in thresholds) for r in rows)))
        for joint in cfg.get("joins",[]):
            rows=[]; limit=tol(joint,"tolerance",.015)
            for f in samples(*joint["range"],joint.get("step",.5)):
                dep=set_frame(scene,f)
                err=(point_ref(scene,dep,joint["a"])-point_ref(scene,dep,joint["b"])).length
                rows.append(dict(frame=f,anchor_error=err))
            result["joins"].append(dict(label=joint["label"],samples=len(rows),tolerance=limit,
                                        worst=worst(rows,"anchor_error"),failed_samples=sum(r["anchor_error"]>limit for r in rows)))
        for marker in cfg.get("markers",[]):
            matches=[m.frame for m in scene.timeline_markers if m.name==marker["name"]]
            delta=matches[0]-marker["frame"] if len(matches)==1 else None
            result["markers"].append(dict(name=marker["name"],expected=marker["frame"],found=matches,delta_frames=delta,
                                          delta_ms=delta*1000/fps if delta is not None else None,
                                          failed_samples=int(delta is None or abs(delta)>tol(marker,"tolerance_frames",0))))
        all_checks=result["contacts"]+result["joins"]+result["markers"]
        if all_checks:result["status"]="fail" if any(x["failed_samples"] for x in all_checks) else "pass"
    finally:
        scene.frame_set(initial[0],subframe=initial[1])
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("config");p.add_argument("--out",required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out=Path(a.out)
    if out.exists() or not out.parent.is_dir():raise ValueError("output must be a new report in an existing folder")
    report=audit(bpy.context.scene,json.loads(Path(a.config).read_text(encoding="utf-8-sig")))
    with out.open("x",encoding="utf-8") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(f"{report['status']}: {out}")

if __name__=="__main__":main()

