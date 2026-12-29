"""Original rigid-block FK motion fixtures. Run in Blender background with -- OUTPUT_DIR."""
import bpy, json, math, sys
from mathutils import Euler, Vector
from pathlib import Path

# Frame, torso pitch/yaw, head pitch, L/R shoulder pitch, L/R hip pitch, clearance.
CLIPS = {
    'idle': ([(1,0,-4,0,-8,5,-5,5,0),(16,4,3,-5,-14,2,-5,5,0),(31,0,-4,0,-8,5,-5,5,0)], {'Loop in':1,'Loop out':31}),
    'run': ([(1,14,-10,-5,43,-49,-31,30,0),(4,15,-6,-4,25,-29,-12,45,0),(8,11,0,-3,-4,3,16,5,.12),(13,14,10,-5,-49,43,30,-31,0),(16,15,6,-4,-29,25,45,-12,0),(20,11,0,-3,3,-4,5,16,.12),(25,14,-10,-5,43,-49,-31,30,0)], {'Plant L':1,'Flight 1':8,'Plant R':13,'Flight 2':20,'Loop out':25}),
    'throw': ([(1,0,-4,0,-9,8,-12,11,0),(10,3,-33,5,-29,40,-21,15,0),(16,-5,-45,6,-39,65,-25,17,0),(20,11,-11,-4,-19,-29,-20,14,0),(22,20,18,-8,4,-95,-23,16,0),(26,24,29,-6,13,-72,-29,20,0),(32,10,17,-2,-8,-24,-18,13,0),(40,0,-4,0,-9,8,-12,11,0)], {'Coil':10,'Anticipation':16,'Release':22,'Follow-through':26,'Settle':40}),
    'landing': ([(1,3,-9,-4,-40,-31,-38,15,1.4),(7,5,-5,-6,-28,-27,-27,14,.42),(10,15,2,-12,-23,-26,-22,17,0),(13,29,5,-19,-48,-40,-32,26,0),(21,10,2,-7,-23,-13,-17,14,0),(30,0,-4,0,-9,8,-12,11,0)], {'Airborne':1,'Contact':10,'Compression':13,'Recover':21}),
}

# Anatomical left is +X when facing -Y.
BODY = {
    'Torso': ((0,0,1.64),(0,0,2.75),(0,0,2.20),(1.18,.67,1.12),(.07,.61,.56,1)),
    'Head': ((0,0,2.75),(0,0,3.31),(0,-.02,3.09),(.72,.65,.66),(.98,.77,.44,1)),
    'Left Arm': ((.83,0,2.61),(.83,0,1.49),(.83,0,2.07),(.48,.53,1.12),(.12,.42,.71,1)),
    'Right Arm': ((-.83,0,2.61),(-.83,0,1.49),(-.83,0,2.07),(.48,.53,1.12),(.88,.33,.30,1)),
    'Left Leg': ((.29,0,1.65),(.29,0,.18),(.29,-.05,.88),(.51,.63,1.58),(.11,.24,.46,1)),
    'Right Leg': ((-.29,0,1.65),(-.29,0,.18),(-.29,-.05,.88),(.51,.63,1.58),(.48,.22,.41,1)),
}

def cube(name, loc, dims, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims; o.color=color
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    bevel=o.modifiers.new('Readable edges','BEVEL'); bevel.width=.025; bevel.segments=2
    return o

def pose(bone, x=0, z=0):
    r=bone.bone.matrix_local.to_quaternion()
    turn=Euler((math.radians(x),0,math.radians(z))).to_quaternion()
    bone.rotation_mode='XYZ'; bone.rotation_euler=(r.inverted() @ turn @ r).to_euler('XYZ')

def build(name, rows, markers, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene; scene.name=name.title()+' | R6-style motion lab'
    scene.render.fps=30; scene.frame_start=1; scene.frame_end=rows[-1][0]
    arm=bpy.data.armatures.new('Rigid block FK'); rig=bpy.data.objects.new('MotionLab Rig',arm)
    scene.collection.objects.link(rig); bpy.context.view_layer.objects.active=rig
    rig.select_set(True); rig.show_in_front=True; bpy.ops.object.mode_set(mode='EDIT')
    root=arm.edit_bones.new('Root'); root.head=(0,0,1.64); root.tail=(0,0,1.91)
    for part,(head,tail,*_) in BODY.items():
        b=arm.edit_bones.new(part); b.head=head; b.tail=tail
        b.parent=root if part=='Torso' else arm.edit_bones['Torso']
    bpy.ops.object.mode_set(mode='OBJECT')
    pieces={}
    for part,(_,__,loc,dims,col) in BODY.items():
        o=cube(part,loc,dims,col); world=o.matrix_world.copy()
        o.parent=rig; o.parent_type='BONE'; o.parent_bone=part
        bpy.context.view_layer.update(); o.matrix_world=world; pieces[part]=o
    for f,tx,tz,h,la,ra,ll,rl,hgt in rows:
        for part,(x,z) in zip(BODY,[(tx,tz),(h,-tz*.3),(la,7),(ra,-7),(ll,0),(rl,0)]):
            pb=rig.pose.bones[part]; pose(pb,x,z); pb.keyframe_insert('rotation_euler',frame=f,group=part)
    rig.animation_data.action.name=name.title()+' | original FK motion'
    rig['Scope']='Original rigid-block diagnostic FK. Not a Roblox runtime or Motor6D rig.'
    rig['Run policy']='Intentional in-place run. Floor clearance is not foot-lock or root-motion validation.'
    for label,frame in markers.items(): scene.timeline_markers.new(label,frame=frame)
    def clearance(f):
        for a,b in zip(rows,rows[1:]):
            if a[0]<=f<=b[0]:
                t=(f-a[0])/(b[0]-a[0]); t=t*t*(3-2*t)
                return a[-1]+t*(b[-1]-a[-1])
        return rows[-1][-1]
    def lowest():
        return min((pieces[part].matrix_world @ Vector(v)).z for part in ('Left Leg','Right Leg') for v in pieces[part].bound_box)
    for f in range(1,scene.frame_end+1):
        scene.frame_set(f); rig.location.z += clearance(f)-lowest()
        rig.keyframe_insert('location',index=2,frame=f,group='Root floor clearance')
    maximum=0
    for f in range(1,scene.frame_end+1):
        scene.frame_set(f); maximum=max(maximum,abs(lowest()-clearance(f)))
    assert maximum<.002, (name,maximum)
    assert len(arm.bones)==7 and len(pieces)==6
    cube('Preview stage (do not export)',(0,0,-.12),(12,12,.24),(.10,.14,.23,1))
    scene.render.engine='BLENDER_WORKBENCH'; shade=scene.display.shading
    shade.color_type='OBJECT'; shade.show_cavity=True; shade.cavity_type='BOTH'; shade.show_shadows=True
    shade.show_object_outline=True; shade.object_outline_color=(.025,.032,.045); shade.background_type='WORLD'
    scene.world=bpy.data.worlds.new('Backdrop'); scene.world.color=(.055,.073,.105)
    bpy.ops.object.camera_add(location=(6,-9,4.7)); cam=bpy.context.object
    cam.rotation_euler=(Vector((0,0,1.9))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO'; cam.data.ortho_scale=5.8; scene.camera=cam
    scene.render.resolution_x=720; scene.render.resolution_y=540; scene.render.resolution_percentage=100
    scene.frame_set(1); bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True); bpy.context.view_layer.objects.active=rig
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name.title()+'.blend')))
    return {'name':name,'fps':30,'frames':scene.frame_end,'pose_keys':len(rows),'markers':markers,'max_floor_height_error_blender_units':maximum}

if __name__=='__main__':
    directory=Path(sys.argv[sys.argv.index('--')+1]).resolve(); directory.mkdir(parents=True,exist_ok=True)
    reports=[build(name,rows,markers,directory) for name,(rows,markers) in CLIPS.items()]
    (directory/'validation.json').write_text(json.dumps(reports,indent=2)+'\n')

