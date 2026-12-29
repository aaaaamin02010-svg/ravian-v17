"""Bake rotation-only bone retargeting with explicit map and world-rest alignment."""
import argparse,json,math,sys
from pathlib import Path
import bpy
from mathutils import Quaternion

def retarget(scene,src,dst,mapping,start,end,basis):
    if src==dst or src.type!='ARMATURE' or dst.type!='ARMATURE':raise ValueError('select two distinct armatures')
    if not mapping or len(set(mapping.values()))!=len(mapping):raise ValueError('map each named source and target at most once')
    if not src.animation_data or not src.animation_data.action:raise ValueError('assign a source action first')
    if dst.animation_data and (dst.animation_data.action or dst.animation_data.nla_tracks or dst.animation_data.drivers):
        raise ValueError('target must be a clean, unconstrained deform rig with no existing animation')
    if any(dst.pose.bones[t].constraints for t in mapping.values()):raise ValueError('bake to unconstrained deform bones only')
    if any(t not in dst.pose.bones for t in mapping.values()):raise ValueError('target mapping name missing')
    if any(s not in src.pose.bones for s in mapping):raise ValueError('source mapping name missing')
    for obj in (src,dst):
        sc=obj.matrix_world.to_scale()
        if min(sc)<=0 or max(sc)-min(sc)>1e-5:raise ValueError('apply nonuniform or mirrored armature scale before retarget')
    pairs=sorted(mapping.items(),key=lambda pair:len(dst.pose.bones[pair[1]].parent_recursive))
    previous={}
    max_error=0.0
    for frame in range(start,end+1):
        scene.frame_set(frame)
        dep=bpy.context.evaluated_depsgraph_get()
        evaluated=src.evaluated_get(dep)
        wanted={}
        for s,t in pairs:
            src_rest=(evaluated.matrix_world@evaluated.data.bones[s].matrix_local).to_quaternion()
            src_pose=(evaluated.matrix_world@evaluated.pose.bones[s].matrix).to_quaternion()
            dst_rest=(dst.matrix_world@dst.data.bones[t].matrix_local).to_quaternion()
            desired=basis@(src_pose@src_rest.inverted())@basis.inverted()@dst_rest
            wanted[t]=dst.matrix_world.to_quaternion().inverted()@desired
        for s,t in pairs:
            bone=dst.pose.bones[t]
            mat=wanted[t].to_matrix().to_4x4();mat.translation=bone.matrix.translation
            bone.rotation_mode='QUATERNION'
            bone.matrix=mat
            bpy.context.view_layer.update()
            q=bone.rotation_quaternion.copy()
            if t in previous:q.make_compatible(previous[t])
            bone.rotation_quaternion=q
            previous[t]=q.copy()
            bone.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=t)
            bpy.context.view_layer.update()
            actual=bone.matrix.to_quaternion()
            max_error=max(max_error,2*math.acos(max(0,min(1,abs(actual.dot(wanted[t]))))))
    scene.frame_set(start)
    return dict(frames=end-start+1,bones=len(pairs),baked=dst.animation_data.action.name,
                max_eval_orientation_delta_radians=max_error,root_translation='not transferred',
                contacts='not fixed: verify world-space foot plants independently')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('config',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    out=a.output.resolve()
    if out.suffix!='.blend' or out.exists():raise ValueError('use a new .blend output')
    cfg=json.loads(a.config.read_text(encoding='utf-8'));start,end=cfg['frames']
    if type(start) is not int or type(end) is not int or not 0<=start<=end or end-start>=600:raise ValueError('invalid frame span')
    basis=Quaternion(cfg.get('align_wxyz',[1,0,0,0]))
    if basis.magnitude<1e-6:raise ValueError('invalid alignment quaternion')
    basis.normalize()
    sc=bpy.context.scene
    result=retarget(sc,sc.objects[cfg['source']],sc.objects[cfg['target']],cfg['bones'],start,end,basis)
    bpy.ops.wm.save_as_mainfile(filepath=str(out),relative_remap=True)
    print(json.dumps(result))
if __name__=='__main__':main()
