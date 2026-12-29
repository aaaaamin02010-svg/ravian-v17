"""Run headless Blender to build original editable, low-poly VFX geometry."""
from __future__ import annotations
import argparse, math, sys, random
from pathlib import Path
import bpy
from mathutils import Vector

P = math.pi
Q = 2*P
RGB = {
    'Ink Violet':(.11,.057,.31),
    'Violet Rim':(.43,.20,.94),
    'Blue Glass':(.24,.74,.99),
    'Silver Edge':(.79,.92,1),
    'Dust Sand':(.67,.44,.33),
    'Dust Shadow':(.39,.25,.27),
    'Honey Spark':(1,.56,.16),
}
MAT = {}
rows = []

def collection(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def mesh(name, verts, tris, group, palette, location=(0,0,0)):
    m=bpy.data.meshes.new(name)
    m.from_pydata(verts,[],tris);m.update()
    o=bpy.data.objects.new(name,m)
    group.objects.link(o)
    o.location=location
    for color in palette:
        m.materials.append(MAT[color])
    o.color = MAT[palette[0]].diffuse_color
    o['source'] = 'Original procedural Roblox Asset Director VFX mesh'
    rows.append(o)
    return o

def ribbon(name, segments, path, width, group, palette, position, across='radial', full=False):
    vertices=[]; uv=[]; faces=[]
    for j in range(segments+1):
        t=j/segments
        x,y,z=path(t)
        a=math.atan2(y,x)
        r=width(t)
        for side in [-1,1]:
            if across=='radial':
                vertices.append((x+side*r*math.cos(a),y+side*r*math.sin(a),z))
            else:
                vertices.append((x,y,z+side*r))
            uv.append((t,(side+1)/2))
        if j:
            k=j*2
            faces.extend([(k-2,k-1,k+1),(k-2,k+1,k)])
    o=mesh(name,vertices,faces,group,palette,position)
    layer=o.data.uv_layers.new(name='Strip UV')
    for poly in o.data.polygons:
        for idx in poly.loop_indices:
            layer.data[idx].uv=uv[o.data.loops[idx].vertex_index]
    return o

def arc_points(radius,z,start,angle):
    def fn(t):
        a=start+angle*t
        return (radius*math.cos(a),radius*math.sin(a),z+.052*math.sin(a*4)**2)
    return fn

def rock(name, radius, group, palette, position, seed, spike=False):
    rnd=random.Random(seed)
    sides=5 if spike else 7
    vs=[]; ts=[]
    for ring, elevation in enumerate([-.10, .13] if spike else [-.32,.13]):
        for j in range(sides):
            a=Q*j/sides
            r=radius*(.78+.22*rnd.random())*(.49 if ring and spike else (.87 if ring else 1))
            vs.append((r*math.cos(a),r*math.sin(a),radius*elevation))
    vs += [(0.02*radius,-.04*radius,(2.3 if spike else .62)*radius),(0,0,(-.30 if spike else -.42)*radius)]
    for j in range(sides):
        k=(j+1)%sides
        ts.extend([(j,k,j+sides),(k,k+sides,j+sides),(j+sides,k+sides,sides*2),(k,j,sides*2+1)])
    o=mesh(name,vs,ts,group,palette,position)
    for j,p in enumerate(o.data.polygons): p.material_index=(j%5==0)
    return o

def lightning(group,loc):
    coords=[(-1.02,.72),(-.65,.33),(-.72,.16),(-.22,.25),(-.36,-.19),(.17,-.03),(.09,-.42),(.49,-.31),(1.03,-.71)]
    def branch(name, pts, mul, col, z):
        vertices=[]; faces=[]
        for i,(x,y) in enumerate(pts):
            r=mul*(.12 if i in (0,len(pts)-1) else 1.0)
            vertices.extend([(x,y-r,z),(x,y+r,z)])
            if i:
                k=i*2;faces.extend([(k-2,k-1,k),(k-1,k+1,k)])
        mesh(name,vertices,faces,group,[col],loc)
    for j,(i,sign) in enumerate([(2,-1),(4,1),(6,-1)]):
        x,y=coords[i]
        ps=[(x,y),(x+.20,y+sign*.26),(x+.23,y+sign*.19),(x+.44,y+sign*.45)]
        branch(f'Zap Fork {j+1}',ps,.036,'Blue Glass',.02)
    branch('Zap Outline',coords,.095,'Ink Violet',0)
    branch('Zap Core',coords,.051,'Violet Rim',.02)
    branch('Zap Silver Sliver',coords,.016,'Silver Edge',.04)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--preview', action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    a.out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for k,v in RGB.items():
        m=bpy.data.materials.new(k)
        m.diffuse_color=(*v,1)
        m.use_nodes=True
        m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(*v,1)
        MAT[k]=m
    g=collection('01 • Torn Pressure Ring')
    l=(-2.3,1.52,0)
    for i,(start,angle) in enumerate([(.1,1.39),(1.70,1.03),(3.04,.91),(4.19,1.55)]):
        for name,r,z,w,col in [('Ink',.91,0,.106,'Ink Violet'),('Rim',.98,.045,.039,'Violet Rim'),('Line',1.03,.063,.013,'Silver Edge')]:
            ribbon(f'Torn ring · {i+1:02} · {name}', 14,arc_points(r,z,start,angle),lambda t,w=w: .005+w*math.sin(P*t)**.64,g,[col],l)
    g=collection('02 • Air Sweep Crescent')
    l=(0,1.49,0)
    for name,r,z,w,col,offset in [('Silhouette',.93,0,.14,'Ink Violet',0),('Colour',1.005,.025,.069,'Violet Rim',.14),('Highlight',1.062,.052,.026,'Silver Edge',.33)]:
        ribbon('Air Sweep · '+name,22,arc_points(r,z,.52+offset,3.82-offset*1.5),lambda t,w=w:.004+w*(math.sin(P*t)**.65),g,[col],l)
    g=collection('03 • Spiral Wake')
    l=(2.32,1.40,0)
    for i in range(3):
        def spiral(t,i=i):
            a=Q*(1.08*t+i/3)
            r=.27+.31*t
            return r*math.cos(a), r*math.sin(a),.08+.87*t
        ribbon(f'Wake Ribbon · {i+1}',38,spiral,lambda t:.003+.04*math.sin(P*t)**.67,g,['Blue Glass' if i==1 else 'Violet Rim'],l,across='height')
    g=collection('04 • Forked Static')
    lightning(g,(-2.3,-1.14,.06))
    g=collection('05 • Dust Chips')
    rnd=random.Random(713)
    for i in range(7):
        x,y=rnd.uniform(-.72,.74),rnd.uniform(-.52,.52)
        rock(f'Dust Chip · {i+1}',rnd.uniform(.15,.26),g,['Dust Sand','Dust Shadow'],(x,-1.42+y,.12),713+i)
    g=collection('06 • Air Shards')
    for i in range(7):
        ang=Q*i/7
        r=.50+.23*(i%3)/2
        loc=(2.29+math.cos(ang)*r,-1.42+math.sin(ang)*r,.08)
        o=rock(f'Air Shard · {i+1}',.095+.022*(i%4),g,['Violet Rim','Silver Edge'],loc,523+i,spike=True)
        o.rotation_euler=(0,1.28,ang)
    scene=bpy.context.scene
    props=collection('Preview camera • optional')
    cam=bpy.data.objects.new('FX contact-sheet view',bpy.data.cameras.new('FX contact-sheet view'))
    props.objects.link(cam)
    cam.location=(0,-4.1,9.2)
    cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO';cam.data.ortho_scale=7.4
    scene.camera=cam
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=1200
    scene.render.resolution_y=800
    scene.render.resolution_percentage=100
    scene.display.shading.light='STUDIO'
    scene.display.shading.color_type='MATERIAL'
    scene.display.shading.background_type='WORLD'
    scene.world=bpy.data.worlds.new('Dark backdrop')
    scene.world.color=(.08,.086,.14)
    scene.view_settings.view_transform='Standard'
    scene['library_axes']='Ground rings: XY. Packed mesh directions are local to each object.'
    scene['render_notes']='Editable geometry swatches, not a Roblox gameplay preview.'
    assert len(rows)==38, len(rows)
    for o in rows:
        assert o.data.vertices and o.data.polygons and len(o.data.polygons)<200
        o.data.calc_loop_triangles()
        assert min(poly.area for poly in o.data.polygons)>1e-10, o.name
    bpy.ops.wm.save_as_mainfile(filepath=str(a.out/'FX Geometry.blend'))
    print('Editable mesh kit:',len(rows),'parts;',sum(len(o.data.loop_triangles) for o in rows),'total tris')
    if a.preview:
        scene.render.filepath=str(a.out/'geometry-preview.png'); bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    main()
