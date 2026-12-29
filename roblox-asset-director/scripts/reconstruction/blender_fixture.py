"""Independent Blender FK observation fixture; not a native Roblox avatar.
Run with blender -b --factory-startup --python ... -- create OUT
or blender -b result.blend --python ... -- verify OUT.
"""
import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector,Quaternion
mode,out=sys.argv[sys.argv.index("--")+1:]
out=Path(out)
def write(name,val):
    (out/name).write_text(json.dumps(val,indent=2))
def sample(o):
    cams={"a":{"R":[[1,0,0],[0,1,0],[0,0,1]],"t":[-2,0,8],"f":[500,500],"c":[320,240]},
          "b":{"R":[[1,0,0],[0,1,0],[0,0,1]],"t":[2,0,8],"f":[500,500],"c":[320,240]},
          "c":{"R":[[1,0,0],[0,1,0],[0,0,1]],"t":[0,2,8],"f":[500,500],"c":[320,240]}}
    rows=[]
    for bone in o.pose.bones:
        for local in [(0,.3,.2),(.2,.5,0),(-.2,.7,.3),(0,.8,-.2)]:
            w=o.matrix_world@bone.matrix@Vector(local)
            for view,c in cams.items():
                x,y,z=w+Vector(c["t"])
                rows.append(dict(view=view,bone=bone.name,local=local,xy=[320+500*x/z,240+500*y/z],split="guard" if view=="c" else "train",state="visible"))
    return cams,rows
if mode=="create":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm=bpy.data.armatures.new("Fixture");o=bpy.data.objects.new("Fixture",arm);bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active=o;o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name,h,t,parent in [("Torso",(0,0,0),(0,1,0),None),("Right Arm",(1,0,0),(1,1,0),"Torso"),("Left Arm",(-1,0,0),(-1,1,0),"Torso"),("Head",(0,1,0),(0,2,0),"Torso"),("Right Leg",(.4,-1,0),(.4,0,0),"Torso"),("Left Leg",(-.4,-1,0),(-.4,0,0),"Torso")]:
        b=arm.edit_bones.new(name);b.head=h;b.tail=t
        if parent:b.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"rig.blend"))
    frames=[]
    for i,(a,b) in enumerate([(0.25,-.3),(.5,-.6),(-.3,.3)],1):
        o.pose.bones["Torso"].rotation_mode="QUATERNION";o.pose.bones["Torso"].rotation_quaternion=Quaternion((0,0,1),a)
        o.pose.bones["Right Arm"].rotation_mode="QUATERNION";o.pose.bones["Right Arm"].rotation_quaternion=Quaternion((1,0,0),b)
        bpy.context.view_layer.update();cams,rows=sample(o)
        frames.append(dict(frame=i,observations=rows))
    write("observations.json",dict(cameras=cams,frames=frames))
elif mode=="verify":
    o=bpy.data.objects["Fixture"]
    expected=json.loads((out/"observations.json").read_text())
    maximum=0
    for fr in expected["frames"]:
        bpy.context.scene.frame_set(fr["frame"])
        _,rows=sample(o)
        for ref,got in zip(fr["observations"],rows,strict=True):
            assert ref["bone"]==got["bone"] and ref["view"]==got["view"]
            maximum=max(maximum,math.dist(ref["xy"],got["xy"]))
    write("blender-check.json",dict(max_pixel_error=maximum,frames=len(expected["frames"]),bones=len(o.pose.bones),scope="synthetic six-bone fixture in Blender, not native Roblox Studio"))
    assert maximum<.002,maximum
else:raise ValueError(mode)
