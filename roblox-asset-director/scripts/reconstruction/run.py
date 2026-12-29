"""CLI for reference reconstruction; run from any directory with Python."""
import argparse,json,hashlib
from pathlib import Path
def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument("lane",choices=["camera","geometry","rig","vfx","license"])
    p.add_argument("input",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args()
    data=json.loads(a.input.read_text(encoding="utf-8"))
    if a.output.exists():raise SystemExit("Refusing existing output directory")
    if a.lane=="license":
        from rights import check
        result=check(data,a.input.parent)
    else:
        from engine import fit_camera,fit_geometry,fit_rig,fit_vfx
        if a.lane=="vfx":
            import numpy as np
            from PIL import Image
            paths=[a.input.parent/p for p in data["alpha_files"]]
            frames=np.stack([np.asarray(Image.open(p).convert("L"),dtype=float)/255 for p in paths])
            result,masks=fit_vfx(data,frames)
            result["alpha_sha256"]=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        else:result={"camera":fit_camera,"geometry":fit_geometry,"rig":fit_rig}[a.lane](data)
    result["input_sha256"]=hashlib.sha256(a.input.read_bytes()).hexdigest()
    a.output.mkdir(parents=True)
    if a.lane=="geometry":
        names=list(result["points"]); lines=["# Sparse triangulated landmarks; supplied faces"]
        lines+=["v "+" ".join(map(str,result["points"][n])) for n in names]
        lines+=["f "+" ".join(str(names.index(n)+1) for n in f) for f in result["faces"]]
        (a.output/"geometry.obj").write_text("\n".join(lines)+"\n")
    if a.lane=="vfx":
        for i,mask in enumerate(masks):
            im=Image.new("RGBA",(mask.shape[1],mask.shape[0]),"white")
            im.putalpha(Image.fromarray(np.rint(np.clip(mask,0,1)*255).astype("uint8")))
            im.save(a.output/f"alpha_{i:04}.png")
    (a.output/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    if a.lane=="license" and not result["eligible"]:raise SystemExit(2)
if __name__=="__main__":main()
