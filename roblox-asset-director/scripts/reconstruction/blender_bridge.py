"""Blender 4.x background: export actual rest rig; import fitted local rotations on a NEW copy."""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Quaternion,Vector,Matrix

def read(p):return json.loads(Path(p).read_text())
def write(p,x):
    with Path(p).open("x") as f:json.dump(x,f,indent=2)
def rig(name):
    o=bpy.data.objects.get(name)
    if o is None or o.type!="ARMATURE":raise ValueError("unknown armature")
    if o.constraints or any(p.constraints for p in o.pose.bones):raise ValueError("constraint-driven rig not supported by direct FK bridge; use separate bake")
    if any((p.scale-Vector((1,1,1))).length>1e-5 or p.location.length>1e-5 for p in o.pose.bones):
        raise ValueError("nonzero pose translation or scale; direct FK bridge would be inaccurate")
    return o
def rest(o):
    out=[]
    def visit(b):
        local=b.parent.matrix_local.inverted()@b.matrix_local if b.parent else o.matrix_world@b.matrix_local
        out.append(dict(name=b.name,parent=b.parent.name if b.parent else None,rest=[list(r) for r in local]))
        for child in b.children:visit(child)
    for b in o.data.bones:
        if not b.parent:visit(b)
    return out
def main():
    mode,name,*args=sys.argv[sys.argv.index("--")+1:]
    o=rig(name)
    if mode=="export":
        write(args[0],{"bones":rest(o),"scope":"world rest root, parent-relative child rest; same coordinate system as calibration"})
    elif mode=="apply":
        result=read(args[0]);dest=Path(args[1]).resolve()
        if dest.exists() or dest==Path(bpy.data.filepath).resolve():raise ValueError("new .blend required")
        actual=rest(o)
        if result["bones"]!=[b["name"] for b in actual]:raise ValueError("bone mapping mismatch")
        if len(result["rest_matrices"])!=len(actual) or any(abs(x-y)>1e-5 for mat,b in zip(result["rest_matrices"],actual) for row,actualrow in zip(mat,b["rest"],strict=True) for x,y in zip(row,actualrow,strict=True)):raise ValueError("rest basis changed since fit")
        # Preserve original action; use copied scene file and a fresh action on target.
        o.animation_data_create()
        if o.animation_data.nla_tracks:raise ValueError("NLA present; isolate target action on copy first")
        if o.animation_data.action:o.animation_data.action.use_fake_user=True
        o.animation_data.action=bpy.data.actions.new("V13 fitted reference")
        base=o.location.copy()
        linear=o.parent.matrix_world.to_3x3().inverted() if o.parent else Matrix.Identity(3)
        for fr in result["frames"]:
            frame=fr["frame"]
            if type(frame) is not int:raise ValueError("integer frame required; map original PTS explicitly")
            for name,rv in zip(result["bones"],fr["rotvec"],strict=True):
                bone=o.pose.bones[name];v=Vector(rv);bone.rotation_mode="QUATERNION"
                bone.rotation_quaternion=Quaternion(v.normalized(),v.length) if v.length>1e-8 else Quaternion()
                bone.keyframe_insert(data_path="rotation_quaternion",frame=frame,group=name)
            o.location=base+linear@Vector(fr["root"]);o.keyframe_insert(data_path="location",frame=frame)
        bpy.context.scene.frame_set(result["frames"][0]["frame"])
        bpy.ops.wm.save_as_mainfile(filepath=str(dest))
    else:raise ValueError("export or apply")
main()
