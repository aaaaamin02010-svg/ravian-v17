"""Synthetic independent forward observations, no assets from existing games.
Generator uses analytic rotations and projection rather than engine forward/project.
Run writes reproducible numeric report to fresh path.
"""
import json,sys,math,tempfile,hashlib,subprocess,copy
from pathlib import Path
import numpy as np
from engine import fit_camera,fit_geometry,fit_rig,fit_vfx,guarded
from rights import check

I=np.eye(3).tolist()
def cam(x=0,y=0,z=6):return {"R":I,"t":[x,y,z],"f":[500,500],"c":[320,240]}
def pix(C,p):
    x,y,z=np.array(p)+C["t"]
    return [320+500*x/z,240+500*y/z]
def obs(**kw):return {"state":"visible",**kw}
def rotz(a):
    c,s=math.cos(a),math.sin(a)
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])
def trans(x=0,y=0,z=0):
    a=np.eye(4);a[:3,3]=[x,y,z];return a.tolist()
def main(output):
    rng=np.random.default_rng(1306); report={}
    truth=cam(.36,-.23,7.1);points=rng.uniform(-1,1,(18,3))
    d={"initial":cam(.1,.05,6.4),"fit_focal":True,"observations":[obs(xyz=p.tolist(),xy=pix(truth,p),split="train" if i<12 else "guard") for i,p in enumerate(points)]}
    d["initial"]["f"]=[470,470]
    c=fit_camera(d);report["camera"]=c["report"]
    noisy=copy.deepcopy(d)
    for row in noisy["observations"]:row["xy"]=(np.array(row["xy"])+rng.normal(0,.35,2)).tolist()
    nc=fit_camera(noisy);report["camera_noisy"]=nc["report"]
    assert nc["report"]["accepted"] and nc["report"]["guard_after"]<1.0
    assert c["report"]["accepted"] and c["report"]["guard_after"]<.01
    cams={"a":cam(-1),"b":cam(1),"c":cam(0,1)}
    geom={"cameras":cams,"points":{str(i):[obs(view=n,xy=pix(C,p),split="guard" if n=="c" else "train") for n,C in cams.items()] for i,p in enumerate(points[:5])},"faces":[["0","1","2"]]}
    g=fit_geometry(geom);error=max(np.linalg.norm(np.array(g["points"][str(i)])-p) for i,p in enumerate(points[:5]))
    report["geometry"]={"max_world_error":float(error),"guard_rmse":max(v["guard_rmse"] for v in g["metrics"].values())}
    assert error<1e-7
    # Two rigid segments, off-axis anchors make twist observable. Independent world formula.
    bones=[{"name":"Torso","parent":None,"rest":trans(),"fit":True},{"name":"Arm","parent":"Torso","rest":trans(1,0,0),"fit":True}]
    rig={"bones":bones,"cameras":cams,"frames":[]}; truth_angles=[]
    for fi,(a,b) in enumerate([(0.22,-.37),(.42,-.65),(-.15,.4)]):
        rows=[]
        for name in ["Torso","Arm"]:
            for j,L in enumerate([[0,.4,.3],[.4,0,-.2],[.3,.5,0],[-.1,.2,.4]]):
                p=rotz(a)@L if name=="Torso" else rotz(a)@(np.array([1,0,0])+rotz(b)@L)
                for view,C in cams.items():
                    rows.append(obs(view=view,bone=name,local=L,xy=pix(C,p),split="guard" if view=="c" else "train"))
        rig["frames"].append({"frame":fi+1,"observations":rows})
        truth_angles.append([a,b])
    r=fit_rig(rig);report["rig"]={"frames":[f["report"] for f in r["frames"]],"max_rotation_error_rad":max(abs(f["rotvec"][j][2]-truth_angles[i][j]) for i,f in enumerate(r["frames"]) for j in range(2))}
    assert report["rig"]["max_rotation_error_rad"]<1e-5 and all(f["report"]["accepted"] and f["report"]["guard_after"]<.01 for f in r["frames"])
    # Isolated moving elliptical effect rendered independently pixel by pixel.
    t=np.linspace(0,1,7);q=[14,15,2,-1,5,8,1.5,.8,.48,.34,.88]
    frames=np.zeros((7,32,32))
    for i,ti in enumerate(t):
        for y in range(32):
            for x in range(32):
                distance=math.hypot(x-(14+2*ti),(y-(15-ti))/.8)
                frames[i,y,x]=.88*math.exp(-((distance-5-8*ti)**2)/(2*1.5**2))*math.exp(-((ti-.48)**2)/(2*.34**2))
    v={"times":t.tolist(),"train_indices":[0,2,4,6],"guard_indices":[1,3,5],"initial":[13,14,1,0,4,6,2,1,.4,.4,.7],"bounds":[[5,5,-5,-5,1,0,.4,.4,0,.08,0],[25,25,5,5,12,15,5,1.5,1,1,1]]}
    fx,_=fit_vfx(v,frames);report["vfx"]=fx["report"];assert fx["report"]["accepted"] and fx["report"]["guard_after"]<.001
    # Deliberate regressions, noncommercial and tampered sources must fail.
    x,gate=guarded([0],([-2],[2]),lambda x:x-1,lambda x:x)
    assert not gate["accepted"] and x[0]==0
    report["negative_control"]=gate
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"asset";p.write_bytes(b"original synthetic")
        row=dict(file="asset",sha256=hashlib.sha256(p.read_bytes()).hexdigest(),license="OWNED",source="synthetic",credit="test",license_evidence="original fixture",reviewer="fixture",review_date="2026-12-23",commercial_use_confirmed=True,obligations_recorded=True)
        assert check({"entries":[row]},Path(tmp))["eligible"]
        assert not check({"entries":[dict(row,license="CC-BY-NC-4.0")]},Path(tmp))["eligible"]
        p.write_bytes(b"tampered");assert not check({"entries":[row]},Path(tmp))["eligible"]
    report["license_negative_controls"]="pass"
    # End-to-end CLI serialization, sparse OBJ and quantized PNG evidence.
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        inputs={"camera":d,"geometry":geom,"rig":rig,"vfx":copy.deepcopy(v)}
        inputs["vfx"]["alpha_files"]=[]
        for i,f in enumerate(frames):
            name=f"mask{i}.png";Image.fromarray(np.rint(f*255).astype("uint8")).save(p/name)
            inputs["vfx"]["alpha_files"].append(name)
        for lane,data in inputs.items():
            src=p/(lane+".json");src.write_text(json.dumps(data))
            dest=p/lane
            subprocess.run([sys.executable,str(Path(__file__).with_name("run.py")),lane,str(src),str(dest)],check=True)
            assert (dest/"result.json").is_file()
        assert (p/"geometry"/"geometry.obj").read_text().count("\nf ")==1
        assert len(list((p/"vfx").glob("alpha_*.png")))==7
        quant=json.loads((p/"vfx"/"result.json").read_text())
        assert quant["report"]["accepted"] and quant["report"]["guard_after"]<.003
        report["cli"]={"lanes":["camera","geometry","rig","vfx"],"quantized_alpha_guard_rmse":quant["report"]["guard_after"],"outputs":"result JSON, OBJ, seven RGBA alpha frames"}
    report["scope"]="synthetic known truth, independent analytic generator, withheld views/timestamps; not blind human or real-world video benchmark"
    with open(output,"x") as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=="__main__":main(sys.argv[1])
