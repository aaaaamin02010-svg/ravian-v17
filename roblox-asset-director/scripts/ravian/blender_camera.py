"""In a fresh Blender scene, add a camera for centered intrinsics and an undistorted backplate."""
import sys,json,bpy,math
from mathutils import Matrix
from pathlib import Path
src,dest=sys.argv[sys.argv.index('--')+1:]
data=json.loads(Path(src).read_text('utf8'))
if Path(dest).exists() or bpy.context.scene.objects.get('Ravian Solve'):raise ValueError('Use a fresh destination and scene')
w,h=data['size']; K=data['K']
if max(abs(K[0][2]-w/2),abs(K[1][2]-h/2),abs(K[0][0]-K[1][1]),abs(K[0][1]))>.01 or any(abs(x)>1e-7 for x in data['dist']):
    raise ValueError('Undistort, center and use square pixels first')
s=bpy.context.scene
s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100
s.render.fps=round(data['fps']);s.render.fps_base=s.render.fps/data['fps']
camera=bpy.data.cameras.new('Ravian Solve');ob=bpy.data.objects.new('Ravian Solve',camera)
s.collection.objects.link(ob);s.camera=ob
camera.sensor_fit='HORIZONTAL';camera.lens=K[0][0]*camera.sensor_width/w
ob.rotation_mode='QUATERNION';prev=None
for row in data['frames']:
    f=1+row['frame'];m=Matrix(row['blender_camera_world']);q=m.to_quaternion()
    if prev is not None and prev.dot(q)<0:q.negate()
    ob.location=m.to_translation();ob.rotation_quaternion=q
    ob.keyframe_insert('location',frame=f);ob.keyframe_insert('rotation_quaternion',frame=f)
    prev=q
s.frame_start=1;s.frame_end=f;s.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(dest).resolve()))
