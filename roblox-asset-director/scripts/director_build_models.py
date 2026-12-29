"""Generate an original low-poly prop library in a NEW output directory.

CLI: blender -b -t 2 --python-exit-code 1 --python scripts/director_build_models.py -- --out path/to/new/folder --render
Requires Blender 4.3 or newer; no plugins or network. All measurements are per
exported prefab, not an estimate of mobile performance.
"""
import argparse
import json
import math
from collections import Counter
from pathlib import Path
import struct
import sys

import bpy
from mathutils import Vector

PALETTE = {
    "Midnight": (0x1E2435, .69, 0), "Ink": (0x161A2A, .58, 0), "Graphite": (0x374356, .5, .10),
    "Cobalt": (0x2262D8, .31, .05), "Ice": (0x83E9FF, .31, 0), "Turquoise": (0x1DCBB4, .35, .04),
    "Lagoon": (0x117985, .42, 0), "Citrus": (0xD5FB45, .33, 0), "Butter": (0xFFE17E, .37, 0),
    "Gold": (0xE8A72F, .38, .36), "Amber": (0x9D5528, .50, .20), "Vanilla": (0xFFF0C8, .44, 0),
    "Cinnamon": (0x9A562E, .53, 0), "Walnut": (0x643522, .58, 0), "Maple": (0xD68D4F, .51, 0),
    "Lilac": (0xAC83FF, .38, 0), "Mulberry": (0x663DBC, .40, 0), "Pink": (0xFB8AAB, .40, 0),
    "Vermilion": (0xF36A49, .36, 0), "Deep Rose": (0xAE3E62, .47, 0), "Cream": (0xFFF5E5, .45, 0)
}
MAT = {}


def material(name, srgb, roughness, metallic):
    out = bpy.data.materials.new(name)
    out.use_nodes = True
    linear = []
    for shift in (16, 8, 0):
        n = ((srgb >> shift) & 255) / 255
        linear.append(n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4)
    out.diffuse_color = (*linear, 1)
    bsdf = out.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*linear, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return out


def collection(name):
    out = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(out)
    return out


def obj_to(obj, coll):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    coll.objects.link(obj)


def primitive(name, p, size, mat, kind="box", bevel=0, rotate=(0,0,0), n=12,
              top=None, root=None, coll=None):
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=.5, depth=1)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=.5, radius2=top, depth=1)
    elif kind == "ico":
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n, radius=.5)
    else:
        raise ValueError(kind)
    o = bpy.context.object
    o.name = name
    o.data.name = name + " • geometry"
    if coll:
        obj_to(o, coll)
    if root:
        o.parent = root
    o.location = p
    o.scale = size
    o.rotation_euler = rotate
    o.data.materials.append(MAT[mat])
    if bevel:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mod = o.modifiers.new("Edge highlights", "BEVEL")
        mod.width = min(bevel, min(size)*.39)
        mod.segments = 1
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return o


def maker(label, slug, xy):
    c = collection(label)
    root = bpy.data.objects.new(label + " • Root", None)
    c.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = .28
    root.location = (*xy, 0)
    root["asset_id"] = slug
    root["pivot_note"] = "Floor center, Blender +Z up, face points toward -Y"
    def piece(name, p, d, mat, **kw):
        return primitive(name, p, d, mat, **kw, root=root, coll=c)
    return root, c, piece


def crate():
    root, c, p = maker("01 • Hatch Supply Crate", "hatch-crate", (-3.1, 1.78))
    p("Crate inner shadow", (0,0,.49), (1.82,1.42,.92), "Walnut", bevel=.04)
    p("Base rail", (0,0,.12), (2.08,1.65,.24), "Walnut", bevel=.045)
    for side in (-1,1):
        for k in range(3):
            z=.31+k*.24
            p(f"Front/back plank {side}/{k}", (0,side*.745,z), (1.91,.22,.205), ("Maple","Cinnamon","Maple")[k], bevel=.035)
            p(f"Side plank {side}/{k}", (side*.923,0,z), (.21,1.46,.205), ("Cinnamon","Maple","Cinnamon")[k], bevel=.035)
    for x in (-.87,.87):
        for y in (-.68,.68):
            p("Protective corner post", (x,y,.56), (.24,.28,.95), "Ink", bevel=.035)
            for level in (.25,.83):
                p("Corner post bolt", (x,y*1.215,level), (.11,.06,.11), "Gold", bevel=.016)
    p("Package label", (0,-.873,.57), (.65,.105,.36), "Vanilla", bevel=.045)
    for i,h in enumerate((.11,.17,.14,.19,.10)):
        p("Cargo stripe", (-.184+i*.092,-.932,.57), (.041,.015,h), "Cinnamon", bevel=.006)
    return root,c


def pedestal():
    root,c,p = maker("02 • Hatch Display Pedestal", "display-pedestal", (0,1.78))
    p("Plinth lower block", (0,0,.115), (1.79,1.56,.23), "Ink", bevel=.15)
    p("Contrasting paint line", (0,0,.265), (1.67,1.44,.15), "Turquoise", bevel=.125)
    p("Tapered pedestal body", (0,0,.52), (1.44,1.24,.39), "Lagoon", bevel=.11)
    for x in (-.36,0,.36):
        p("Front panel motif", (x,-.635,.52), (.15,.05,.15), "Citrus", bevel=.017, rotate=(0,math.pi/4,0))
    p("Crown charcoal rest", (0,0,.795), (1.61,1.42,.20), "Ink", bevel=.15)
    p("Crown raised cushion", (0,0,.91), (1.31,1.13,.12), "Ice", bevel=.10)
    p("Center marker", (0,0,.979), (.42,.42,.033), "Turquoise", kind="cylinder", n=8)
    return root,c


def egg():
    root,c,p = maker("03 • Sunglow Hatch Egg", "sunglow-egg", (3.1,1.78))
    n=12
    rings=[(.12,.31),(.32,.58),(.62,.66),(.98,.60),(1.29,.47),(1.53,.29),(1.62,.13)]
    vs=[(0,0,.0)]
    for z,r in rings:
        vs.extend((r*math.cos(math.tau*j/n), r*.90*math.sin(math.tau*j/n), z) for j in range(n))
    vs.append((0,0,1.653))
    faces=[]
    for j in range(n): faces.append((0,1+(j+1)%n,1+j))
    for ring in range(len(rings)-1):
        a=1+ring*n; b=a+n
        for j in range(n):
            k=(j+1)%n
            faces.append((a+j,a+k,b+k,b+j))
    for j in range(n): faces.append((1+(len(rings)-1)*n+j,1+(len(rings)-1)*n+(j+1)%n,len(vs)-1))
    m=bpy.data.meshes.new("Low-sided egg shell")
    m.from_pydata(vs,[],faces)
    m.update()
    o=bpy.data.objects.new("Faceted shell with jagged inlay",m)
    c.objects.link(o);o.parent=root
    for name in ("Butter","Gold","Amber","Cream"): m.materials.append(MAT[name])
    for f in m.polygons:
        i=f.index
        f.material_index=(1 if i<n*2 else (2 if i in (n*3+1,n*3+3,n*4+2,n*4+8,n*4+10) else (3 if i in (n*6+9,n*5+10,n*5+9) else 0)))
    for x in (-.224,.224):
        p("Chick bead eye", (x,-.545,.89), (.115,.081,.15), "Ink", bevel=.022)
        p("Eye catchlight", (x-.016,-.59,.931), (.043,.023,.045), "Cream", bevel=.008)
        p("Blush marking", (x*1.64,-.479,.735), (.145,.042,.078), "Pink", bevel=.021)
    p("Small egg smile", (0,-.591,.741), (.129,.036,.055), "Amber", bevel=.02)
    return root,c


def hatch_pet():
    root,c,p = maker("04 • Pocket Bat Pet", "pocket-bat", (-3.1,-1.72))
    p("Body", (0,0,.55), (1.17,.91,1.04), "Mulberry", bevel=.16)
    p("Face panel", (0,-.426,.59), (1.05,.15,.65), "Lilac", bevel=.115)
    for side in (-1,1):
        p("Angled ear", (side*.38,.02,1.164), (.28,.31,.415), "Mulberry", bevel=.047, rotate=(0,side*.21,0))
        p("Ear center", (side*.405,-.131,1.185), (.124,.043,.238), "Pink", bevel=.029, rotate=(0,side*.21,0))
        p("Back wing", (side*.665,.177,.55), (.54,.215,.287), "Mulberry", bevel=.044, rotate=(0,side*.4,0))
        p("Wing fold", (side*.715,.188,.55), (.35,.235,.13), "Pink", bevel=.025, rotate=(0,side*.4,0))
        p("Foot", (side*.25,-.161,.104), (.272,.30,.185), "Ink", bevel=.057)
        p("Large eye", (side*.198,-.507,.646), (.145,.069,.192), "Ink", bevel=.031)
        p("Eye catchlight", (side*.198-.023,-.546,.702), (.058,.021,.066), "Cream", bevel=.011)
        p("Blush", (side*.327,-.51,.497), (.16,.038,.059), "Pink", bevel=.015)
    p("Smirk", (0,-.525,.47), (.14,.037,.049), "Deep Rose", bevel=.014)
    return root,c


def coins():
    root,c,p = maker("05 • Stamped Coin Tray", "coin-tray", (0,-1.72))
    p("Flat coin tray base", (0,0,.09), (1.91,1.48,.18), "Walnut", bevel=.13)
    p("Coin tray felt", (0,0,.184), (1.67,1.24,.065), "Vermilion", bevel=.12)
    for x,y,n in ((-.48,-.24,3),(.25,-.32,2),(.54,.25,5),(-.08,.31,2)):
        for i in range(n):
            z=.249+i*.106
            p("Ribbed gold rim", (x+.025*(i%2),y,z), (.49,.49,.105), "Gold", kind="cylinder", n=12, bevel=.015)
            p("Raised coin face", (x+.025*(i%2),y,z+.054), (.38,.38,.028), "Butter", kind="cylinder", n=12)
        p("Coin stamped diamond", (x+.025*((n-1)%2),y,z+.074), (.155,.145,.018), "Amber", bevel=.012, rotate=(0,0,math.pi/4))
    return root,c


def tile():
    root,c,p = maker("06 • Studded Landing Tile", "stud-tile", (3.1,-1.72))
    p("Cushioned square plate", (0,0,.12), (1.86,1.82,.24), "Ink", bevel=.085)
    p("Colored top panel", (0,0,.248), (1.79,1.75,.1), "Cobalt", bevel=.074)
    for x in (-.57,0,.57):
        for y in (-.55,0,.55):
            use = (abs(x)>.1 and abs(y)>.1) or abs(x)+abs(y)<.1
            if use:
                p("Rounded hex stud", (x,y,.327), (.28,.28,.125), "Ice", kind="cylinder", n=8, bevel=.016)
                p("Stud inset", (x,y,.397), (.15,.15,.036), "Cobalt", kind="cylinder", n=8, bevel=.008)
    for x in (-.725,.725):
        p("Guide strip", (x,0,.305), (.06,1.2,.022), "Turquoise", bevel=.011)
    return root,c


def select(objects, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    if active:
        bpy.context.view_layer.objects.active=active


def unwrap(o):
    # An independently packed per-object UV layer; no shared atlas claimed.
    select([o],o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.018, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    o.data.uv_layers.active.name="UVMap"
    o["uv_usage"] = "Independent packed islands; palette currently uses solid materials"


def audit(c):
    result={"meshes":0,"triangles":0,"open_or_nonmanifold_edges":0,"missing_or_invalid_uv_faces":0,"zero_area_faces":0,"material_names":[]}
    mats=set()
    for o in c.objects:
        if o.type != "MESH": continue
        result["meshes"]+=1
        m=o.data
        m.calc_loop_triangles()
        result["triangles"]+=len(m.loop_triangles)
        mats.update(x.name for x in m.materials)
        used=Counter(tuple(sorted(key)) for f in m.polygons for key in f.edge_keys)
        result["open_or_nonmanifold_edges"]+=sum(used.get(tuple(sorted(e.vertices)), 0)!=2 for e in m.edges)
        result["zero_area_faces"]+=sum(f.area <= 1e-10 for f in m.polygons)
        uv=m.uv_layers.active
        for f in m.polygons:
            values=[uv.data[k].uv for k in f.loop_indices] if uv else []
            area=abs(sum(a.x*b.y-b.x*a.y for a,b in zip(values, values[1:]+values[:1])))/2
            if not values or area<=1e-9 or any(not all(math.isfinite(v) and -1e-5<=v<=1.00001 for v in xy) for xy in values):
                result["missing_or_invalid_uv_faces"]+=1
                if result["missing_or_invalid_uv_faces"]<5:
                    print("Invalid UV", o.name, f.index, area, [tuple(uv) for uv in values])
    result["material_names"]=sorted(mats)
    return result


def glb_audit(path):
    with path.open("rb") as f:
        magic,version,size=struct.unpack("<4sII",f.read(12))
        length,kind=struct.unpack("<I4s",f.read(8))
        assert (magic,version,size,kind)==(b"glTF",2,path.stat().st_size,b"JSON")
        data=json.loads(f.read(length))
    primitives=[p for m in data["meshes"] for p in m["primitives"]]
    counts=[data["accessors"][p["indices"]]["count"] if "indices" in p else data["accessors"][p["attributes"]["POSITION"]]["count"] for p in primitives]
    assert primitives and all(p.get("mode",4)==4 and n%3==0 and "TEXCOORD_0" in p["attributes"] for p,n in zip(primitives,counts))
    return {"file_triangles":sum(counts)//3,"mesh_primitives":len(primitives),"all_primitives_have_texcoord_0":True}


def aim(o, target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()


def preview():
    scene=bpy.context.scene
    c=collection("Preview Only (not exported)")
    for name,point,power,radius,color in [
        ("Large soft key",(-3.6,-4.3,6.6),950,5.5,(1,.88,.77)),
        ("Cool edge",(4.0,2.9,5.2),1250,4.1,(.55,.72,1)),
        ("Front fill",(2,-6.2,4.7),560,6,(.87,.96,1))
    ]:
        d=bpy.data.lights.new(name,"AREA")
        d.energy=power;d.shape="DISK";d.size=radius;d.color=color
        o=bpy.data.objects.new(name,d);c.objects.link(o)
        o.location=point
        aim(o,(0,0,.5))
    d=bpy.data.cameras.new("Overview")
    d.type="ORTHO";d.ortho_scale=10.15
    o=bpy.data.objects.new("Overview",d);c.objects.link(o)
    o.location=(4.4,-11.4,10.7)
    aim(o,(0,.07,.40))
    scene.camera=o
    primitive("Dark matte proof backdrop",(0,0,-.09),(200,200,.17),"Midnight",coll=c)
    scene.world=bpy.data.worlds.new("Neutral preview fill")
    scene.world.color=(.22,.22,.22)
    scene.render.engine="CYCLES"
    scene.cycles.samples=32
    scene.cycles.use_denoising=False  # Portable CPU rigs may omit OpenImageDenoise.
    scene.render.resolution_x=1140;scene.render.resolution_y=800
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.view_settings.view_transform="AgX"
    return scene


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--render",action="store_true")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out=args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    expected=["director-model-starters.blend","model-qa.json","model-starters.png",
              "hatch-crate.glb","display-pedestal.glb","sunglow-egg.glb","pocket-bat.glb","coin-tray.glb","stud-tile.glb"]
    if any((out/name).exists() for name in expected):
        raise SystemExit("Refusing to overwrite model library. Use a new output folder.")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    for n,(h,r,m) in PALETTE.items():
        MAT[n]=material(n,h,r,m)
    reports={}
    for build in (crate,pedestal,egg,hatch_pet,coins,tile):
        root,c=build()
        meshes=[o for o in c.objects if o.type=="MESH"]
        for o in meshes:
            unwrap(o)
        stats=audit(c)
        assert all(stats[k]==0 for k in ("open_or_nonmanifold_edges","missing_or_invalid_uv_faces","zero_area_faces")), (root.name,stats)
        target=out/(root["asset_id"]+".glb")
        loc=root.location.copy()
        root.location=(0,0,0)
        bpy.context.view_layer.update()
        select([root]+meshes,root)
        bpy.ops.export_scene.gltf(filepath=str(target), export_format="GLB", use_selection=True, export_texcoords=True, export_materials="EXPORT")
        root.location=loc
        bpy.context.view_layer.update()
        stats.update(glb_audit(target))
        assert stats["triangles"]==stats["file_triangles"], (root.name,stats)
        stats.update({"label":c.name,"file":target.name,"pivot":"Floor center","source":"Original, procedural kit","editability":"Separate meshes, materials, independent UVs"})
        reports[root["asset_id"]]=stats
    scene=preview()
    scene.render.filepath="//model-starters.png"
    select([])
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"director-model-starters.blend"))
    if args.render:
        bpy.ops.render.render(write_still=True)
    (out/"model-qa.json").write_text(json.dumps({
        "platform":"Blender " + bpy.app.version_string,
        "status":"Blender mesh QA and GLB structural QA passed; Studio mobile performance not tested.",
        "preview":"model-starters.png" if args.render else None,
        "presets":{n:{"sRGB":"#%06X"%h,"roughness":r,"metallic":m} for n,(h,r,m) in PALETTE.items()},
        "models":reports},indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()

