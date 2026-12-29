"""V13 local, bounded reconstruction solvers. No downloads or source mutation."""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

def arr(x, shape=None):
    a=np.asarray(x,dtype=float)
    if (shape is not None and a.shape!=shape) or not np.isfinite(a).all():
        raise ValueError("invalid shape or nonfinite data")
    return a

def project(camera, points):
    """World -> pixel: camera +Z forward, +X right, +Y down."""
    p=np.asarray(points)@arr(camera["R"],(3,3)).T+arr(camera["t"],(3,))
    if np.any(p[...,2]<=1e-5): raise ValueError("point behind camera")
    f=arr(camera["f"],(2,)); c=arr(camera["c"],(2,))
    if np.any(f<=0): raise ValueError("nonpositive focal length")
    return p[...,:2]/p[...,2,None]*f+c

def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x)**2)))

def guarded(initial, bounds, fit, guard, max_nfev=180, tolerance=0.05):
    """Optimize training only. Guard data may veto, never drive parameter updates."""
    x=arr(initial)
    lo,hi=map(arr,bounds)
    if x.shape!=lo.shape or x.shape!=hi.shape or np.any(lo>=hi): raise ValueError("invalid bounds")
    if not len(fit(x)) or not len(guard(x)): raise ValueError("training and independent guard observations required")
    before,gb=rms(fit(x)),rms(guard(x))
    sol=least_squares(fit,x,bounds=(lo,hi),loss="soft_l1",f_scale=1.,max_nfev=max_nfev)
    after,ga=rms(fit(sol.x)),rms(guard(sol.x))
    rank=int(np.linalg.matrix_rank(sol.jac))
    identifiable=rank==len(x)
    ok=bool(identifiable and after<before-1e-9 and ga<=gb+tolerance and np.isfinite(sol.x).all())
    return (sol.x if ok else x),dict(accepted=ok,train_before=before,train_after=after,
        guard_before=gb,guard_after=ga,jacobian_rank=rank,parameter_count=len(x),evaluations=sol.nfev,optimizer_success=bool(sol.success),
        candidate=sol.x.tolist(),retained="candidate" if ok else "baseline")

def camera_matrix(c):
    K=np.array([[c["f"][0],0,c["c"][0]],[0,c["f"][1],c["c"][1]],[0,0,1]])
    return K@np.column_stack([c["R"],c["t"]])

def split(rows):
    train=[r for r in rows if r.get("split")=="train" and r.get("state")=="visible"]
    guard=[r for r in rows if r.get("split")=="guard" and r.get("state")=="visible"]
    if not train or not guard: raise ValueError("need visible train and guard observations")
    return train,guard

def fit_camera(d):
    train,guard=split(d["observations"])
    if {tuple(r["xyz"]) for r in train}&{tuple(r["xyz"]) for r in guard}:raise ValueError("camera guard repeats training points")
    xyz=arr([r["xyz"] for r in train])
    if len(train)<6 or np.linalg.matrix_rank(xyz-xyz.mean(0))<3:
        raise ValueError("need six or more noncoplanar calibration points")
    init=d["initial"]; c=arr(init["c"],(2,)); f=arr(init["f"],(2,))
    fit_f=bool(d.get("fit_focal",False))
    x=np.r_[Rotation.from_matrix(arr(init["R"],(3,3))).as_rotvec(),init["t"],0.] if fit_f else np.r_[Rotation.from_matrix(init["R"]).as_rotvec(),init["t"]]
    def cam(q):
        return dict(R=Rotation.from_rotvec(q[:3]).as_matrix().tolist(),t=q[3:6].tolist(),f=(f*np.exp(q[6]) if fit_f else f).tolist(),c=c.tolist())
    def err(q,rows):
        try:return (project(cam(q),arr([r["xyz"] for r in rows]))-arr([r["xy"] for r in rows])).ravel()
        except ValueError:return np.full(2*len(rows),1e6)
    span=arr(d.get("translation_span",[5,5,5]),(3,))
    delta=np.r_[np.full(3,1.2),span,1.] if fit_f else np.r_[np.full(3,1.2),span]
    q,report=guarded(x,(x-delta,x+delta),lambda q:err(q,train),lambda q:err(q,guard))
    return dict(camera=cam(q),report=report,units="pixel coordinate RMSE")

def triangulate(cameras, rows):
    if len({r["view"] for r in rows})<2:raise ValueError("need >=2 distinct views")
    A=[]
    for r in rows:
        P=camera_matrix(cameras[r["view"]]);u,v=arr(r["xy"],(2,))
        A.extend([u*P[2]-P[0],v*P[2]-P[1]])
    A=arr(A)
    if np.linalg.matrix_rank(A)<3:raise ValueError("degenerate triangulation")
    _,_,vh=np.linalg.svd(A)
    if abs(vh[-1,3])<1e-9:raise ValueError("point at infinity")
    x=vh[-1,:3]/vh[-1,3]
    # Reject near-parallel rays rather than pretending depth is known.
    centers=[-arr(cameras[r["view"]]["R"]).T@arr(cameras[r["view"]]["t"]) for r in rows]
    rays=[(x-c)/np.linalg.norm(x-c) for c in centers]
    if max(np.linalg.norm(np.cross(a,b)) for a in rays for b in rays)<0.015:
        raise ValueError("insufficient parallax")
    for r in rows: project(cameras[r["view"]],[x])
    return x

def fit_geometry(d):
    cameras=d["cameras"]; points={}; metrics={}
    for name,rows in d["points"].items():
        tr,gu=split(rows)
        if {r["view"] for r in tr}&{r["view"] for r in gu}:raise ValueError("geometry guard must use different views")
        x=triangulate(cameras,tr)
        def err(q,rs): return np.concatenate([project(cameras[r["view"]],[q])[0]-arr(r["xy"],(2,)) for r in rs])
        # Refine a DLT estimate only with training pixels and retain on guard regression.
        span=float(d.get("refine_span",1.))
        if span<=0:raise ValueError("refine_span must be positive")
        q,rep=guarded(x,(x-span,x+span),lambda q:err(q,tr),lambda q:err(q,gu))
        points[name]=q.tolist(); metrics[name]=dict(report=rep,guard_rmse=rms(err(q,gu)))
    faces=d.get("faces",[])
    if any(len(f)<3 or len(set(f))!=len(f) or not all(n in points for n in f) for f in faces):
        raise ValueError("invalid face topology")
    return dict(points=points,faces=faces,metrics=metrics,scope="sparse matched landmarks; explicit user topology only")

def forward(bones, q, root):
    """Local rest matrix relative to parent; rotvec in bone-local coordinates."""
    world={}
    for i,b in enumerate(bones):
        local=arr(b["rest"],(4,4)).copy()
        m=np.eye(4);m[:3,:3]=Rotation.from_rotvec(q[i*3:i*3+3]).as_matrix()
        if b["name"] in world:raise ValueError("duplicate bone")
        p=world[b["parent"]] if b.get("parent") else np.eye(4)
        world[b["name"]]=p@local@m
    for m in world.values():m[:3,3]+=root
    return world

def fit_rig(d):
    bones=d["bones"]; cameras=d["cameras"]; n=len(bones)
    if not n or len({b["name"] for b in bones})!=n:raise ValueError("bad bone list")
    active=[i for i,b in enumerate(bones) if b.get("fit",True)]
    if not active:raise ValueError("no fit bones")
    result=[]; previous=None
    for frame in d["frames"]:
        tr,gu=split(frame["observations"])
        keys=[(r["view"],r["bone"],tuple(r["local"])) for r in tr+gu]
        if len(set(keys))!=len(keys):raise ValueError("duplicate rig observation")
        base=arr(frame.get("initial_rotvec",previous if previous is not None else np.zeros((n,3))),(n,3))
        root=arr(frame.get("root",[0,0,0]),(3,))
        fit_root=bool(frame.get("fit_root",False))
        x=np.r_[base[active].ravel(),root] if fit_root else base[active].ravel()
        def unpack(q):
            rot=base.copy();rot[active]=q[:len(active)*3].reshape(-1,3)
            return rot,q[-3:] if fit_root else root
        def predicted(q,rows):
            rot,r=unpack(q); mats=forward(bones,rot.ravel(),r)
            return np.concatenate([project(cameras[o["view"]],[(mats[o["bone"]]@np.r_[arr(o["local"],(3,)),1])[:3]])[0]-arr(o["xy"],(2,)) for o in rows])
        if 2*len(tr)<len(x):raise ValueError("underdetermined active parameters; lock bones or add observations")
        lo=[];hi=[]
        for i in active:
            lo.extend(bones[i].get("lower",[-2.8]*3));hi.extend(bones[i].get("upper",[2.8]*3))
        if fit_root:
            span=arr(frame.get("root_span",[1,1,1]),(3,));lo.extend(root-span);hi.extend(root+span)
        def err(q,rs):
            try:return predicted(q,rs)
            except ValueError:return np.full(2*len(rs),1e6)
        q,rep=guarded(x,(lo,hi),lambda q:err(q,tr),lambda q:err(q,gu))
        previous,r=unpack(q)
        result.append(dict(frame=frame["frame"],rotvec=previous.tolist(),root=r.tolist(),report=rep))
    if any(a["frame"]>=b["frame"] for a,b in zip(result,result[1:])):raise ValueError("frames must increase")
    return dict(bones=[b["name"] for b in bones],rest_matrices=[b["rest"] for b in bones],frames=result,scope="local rigid FK fit; depth/twist ambiguity remains")

def ring_pixels(q, t, xy):
    """Isolated moving elliptical ring + Gaussian temporal envelope; alpha in [0,1]."""
    cx,cy,vx,vy,r,vr,w,aspect,peak,tw,amp=q
    x=xy[...,0]-cx-vx*t;y=(xy[...,1]-cy-vy*t)/aspect
    radius=np.sqrt(x*x+y*y)
    return amp*np.exp(-.5*((radius-r-vr*t)/w)**2-.5*((t-peak)/tw)**2)

def fit_vfx(d, frames):
    # frames: T,H,W alpha, same crop; split entire timestamps, not adjacent pixels.
    a=arr(frames);t=arr(d["times"],(len(a),))
    if a.ndim!=3 or np.any((a<0)|(a>1)):raise ValueError("need isolated alpha frames")
    train=np.asarray(d["train_indices"],int); guard=np.asarray(d["guard_indices"],int)
    if not len(train) or not len(guard) or set(train)&set(guard) or min(*train,*guard)<0 or max(*train,*guard)>=len(a):
        raise ValueError("invalid holdout split")
    y,x=np.indices(a.shape[1:]);xy=np.stack([x,y],axis=-1)
    def err(q,idx):return np.concatenate([(ring_pixels(q,t[i],xy)-a[i]).ravel() for i in idx])
    x0=arr(d["initial"],(11,));lo,hi=map(arr,d["bounds"])
    if any(lo[i]<=0 for i in (4,6,7,9)) or lo[10]<0 or hi[10]>1:raise ValueError("invalid positive parameter bounds")
    q,rep=guarded(x0,(lo,hi),lambda q:err(q,train),lambda q:err(q,guard),max_nfev=100,tolerance=.002)
    return dict(parameters=q.tolist(),report=rep,parameter_names="cx cy vx vy radius radius_speed width aspect peak time_width amplitude".split()),np.stack([ring_pixels(q,ti,xy) for ti in t])
