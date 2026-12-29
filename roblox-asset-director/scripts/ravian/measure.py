"""Measurements for Ravian. No model downloads. Coordinates and units are explicit."""
import argparse, json, math
from pathlib import Path
import numpy as np
import cv2 as cv

def check(condition, message):
    if not condition:
        raise ValueError(message)

def arr(value):
    a = np.asarray(value, dtype=float)
    check(np.isfinite(a).all(), 'Nonfinite input')
    return a

def read(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))

def save(p, obj):
    with open(p,'x',encoding='utf8') as out:
        json.dump(obj,out,allow_nan=False,indent=2)

def frame_stream(path):
    cap=cv.VideoCapture(str(path))
    try:
        fps=cap.get(cv.CAP_PROP_FPS)
        check(cap.isOpened() and fps>0 and math.isfinite(fps),'Unreadable clip or FPS')
        frame=0
        while True:
            ok,im=cap.read()
            if not ok: break
            yield frame,fps,cv.cvtColor(im, cv.COLOR_BGR2GRAY)
            frame+=1
        check(frame>0,'Empty clip')
        expect=int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        if expect>0: check(frame==expect, f'Partial decode: {frame} of {expect}')
    finally:
        cap.release()

def scan(path):
    rows=[]; prev=None
    for i,fps,g in frame_stream(path):
        small=cv.resize(g,(160,90),interpolation=cv.INTER_AREA)
        diff=cv.absdiff(small,prev) if prev is not None else np.zeros_like(small)
        d=float(diff.mean()/255)
        rows.append({'frame':i,'seconds':round(i/fps,6),'change':round(d,6),'cut_or_flash':d>0.26})
        prev=small
    return dict(size=list(g.shape[::-1]),fps=fps,frames=rows,
                peak_changes=sorted(rows,key=lambda x:-x['change'])[:6],clock='CFR, frame zero')
    
def calibrate(job):
    # Input photos at the same zoom. Hold out separate images when scoring.
    grid=tuple(job['grid']);unit=job['square']
    check(len(grid)==2 and min(grid)>=3 and unit>0,'Invalid inner-corner grid or square size')
    ref=np.zeros((np.prod(grid),3),np.float32)
    ref[:,:2]=np.mgrid[0:grid[0],0:grid[1]].T.reshape(-1,2)*unit
    pts=[]; size=None; keep=[]
    for f in dict.fromkeys(job['images']):
        g=cv.imread(f,cv.IMREAD_GRAYSCALE)
        check(g is not None,'Unreadable board image')
        if size is None: size=g.shape[::-1]
        check(g.shape[::-1]==size,'All calibration images must use one resolution')
        ok,p=cv.findChessboardCornersSB(g,grid)
        if ok:
            pts.append(p);keep.append(f)
    check(len(pts)>=6,'Use six or more different board angles')
    check(np.max(np.std(np.asarray(pts).reshape(len(pts),-1),axis=0))>4,'Board views too similar')
    rms,K,dist,_,_=cv.calibrateCamera([ref]*len(pts),pts,size,None,None)
    check(np.isfinite(rms) and rms<=job.get('max_rms',2.),'Re-shoot board, high calibration error')
    return dict(K=K.tolist(),dist=dist.ravel().tolist(),rms_px=rms,size=list(size),views=keep)

def solve(job, xy=None, selected=None):
    K=arr(job['K']); dist=arr(job.get('dist',[0]*5))
    w=arr(job['world']); u=arr(job['pixels'] if xy is None else xy)
    check(K.shape==(3,3) and K[0,0]>0 and K[1,1]>0 and np.allclose(K[2],[0,0,1]),'Invalid intrinsics')
    check(w.ndim==2 and w.shape[1]==3 and u.shape==(len(w),2),'Require parallel XYZ and UV lists')
    check(len(np.unique(w,axis=0))==len(w),'Duplicate world anchor')
    guard=job['guard']
    check(len(set(guard))>=2 and min(guard)>=0 and max(guard)<len(w),'Use two or more independent check points')
    available=set(range(len(w))) if selected is None else set(selected)
    tr=sorted(available-set(guard));test=sorted(available.intersection(guard))
    check(len(tr)>=6 and len(test)>=2,'Insufficient independent tracks')
    check(np.linalg.matrix_rank(w[tr]-w[tr].mean(0))==3,'Use non-coplanar anchors')
    cv.setRNGSeed(7)
    ok,r,t,idx=cv.solvePnPRansac(w[tr],u[tr],K,dist,iterationsCount=300,reprojectionError=3.,
                                confidence=.999,flags=cv.SOLVEPNP_EPNP)
    check(ok and idx is not None and len(idx)>=max(6,0.65*len(tr)),'PnP consensus failed')
    a=np.asarray(tr)[idx.ravel()]
    r,t=cv.solvePnPRefineLM(w[a],u[a],K,dist,r,t)
    R=cv.Rodrigues(r)[0]
    check(((w[list(available)]@R.T+t.ravel())[:,2]>0).all(),'Behind camera')
    err=np.linalg.norm(cv.projectPoints(w,r,t,K,dist)[0].reshape(-1,2)-u,axis=1)
    guard_max=float(err[test].max())
    check(guard_max<=job.get('max_guard_px',4.),'Holdout error %.3f px'%guard_max)
    c2w=np.eye(4);c2w[:3,:3]=R.T@np.diag([1,-1,-1]);c2w[:3,3]=(-R.T@t).ravel()
    return dict(inliers=a.tolist(),guard=test,guard_max_px=guard_max,fit_rms_px=float(np.mean(err[a]**2)**.5),
                world_to_cv_R=R.tolist(),world_to_cv_t=t.ravel().tolist(),blender_camera_world=c2w.tolist())

def track(job):
    p=arr(job['pixels']).astype(np.float32).reshape(-1,1,2)
    keep=np.ones(len(p),bool);out=[];prev=None
    for i,fps,g in frame_stream(job['video']):
        check(list(g.shape[::-1])==job['size'],'Mismatched resolution')
        if i in job.get('cuts',[]):raise ValueError('Split at cuts and reseed each clip')
        if prev is not None:
            args=dict(winSize=(21,21),maxLevel=3)
            q,ok,_=cv.calcOpticalFlowPyrLK(prev,g,p,None,**args)
            back,ok2,_=cv.calcOpticalFlowPyrLK(g,prev,q,None,**args)
            keep &= (ok.ravel()==1)&(ok2.ravel()==1)&(np.linalg.norm(back-p,axis=2).ravel()<1.2)
            keep &= ((q.reshape(-1,2)>=0)&(q.reshape(-1,2)<g.shape[::-1])).all(1)
            p=q
        try: rec=solve(job,p.reshape(-1,2),np.flatnonzero(keep).tolist())
        except ValueError as e:raise ValueError(f'Stop and reseed at frame {i}: {e}') from e
        out.append(dict(frame=i,seconds=i/fps,**rec));prev=g
    return dict(frames=out,fps=fps,K=job['K'],size=job['size'],dist=job.get('dist',[]))

names='nose left_eye right_eye left_ear right_ear left_shoulder right_shoulder left_elbow right_elbow left_wrist right_wrist left_hip right_hip left_knee right_knee left_ankle right_ankle'.split()
def pose(job):
    typ=job['format'];fps=job['fps'];cut=job.get('min_confidence',.45)
    check(fps>0 and 0<=cut<=1,'Invalid FPS or confidence')
    check(typ in ('rtmpose3d','alphapose','gem-x'),'Unknown input format')
    frames=[];last=-1
    for row in job['frames']:
        i=row['frame'];check(i>last,'Unsorted or duplicate frame. Split actors and cuts.');last=i
        if typ=='alphapose':
            u=arr(row['keypoints']).reshape(-1,3)
            check(len(u) in (17,133),'Supply COCO17 or WholeBody133 only')
            x=u[:,:2];scores=u[:,2];labels=names
        elif typ=='rtmpose3d':
            x=arr(row['keypoints_3d']);scores=arr(row['scores']);labels=names
            check(x.shape==(133,3),'Export one identified subject per frame')
        else:
            # Either cropped hands or a body export. Explicit mapping avoids SOMA order assumptions.
            x=arr(row['joints_camera']);scores=arr(row['scores']);labels=job['labels']
            check(len(labels)==len(set(labels))==len(x) and x.shape[1:]==(3,),'Require one anatomical label per joint')
        check(scores.shape==(len(x),),'Missing confidence')
        joints={k:x[j] for j,k in enumerate(labels) if scores[j]>=cut}
        if typ=='rtmpose3d' or (typ=='alphapose' and len(x)==133):
            for hand,start in [('left',91),('right',112)]:
                a=np.array([start+j for j in (0,5,9,13,17)])
                if (scores[a]>=cut).all():joints[hand+'_palm']=x[a].mean(0)
        for part in ['hip','shoulder']:
            a,b='left_'+part,'right_'+part
            if a in joints and b in joints:joints[part+'_center']=(joints[a]+joints[b])/2
        axes={}
        for side in ('left_','right_'):
            for limb,a,b in [('arm','shoulder','wrist'),('leg','hip','ankle')]:
                if side+a in joints and side+b in joints:
                    v=joints[side+b]-joints[side+a];l=np.linalg.norm(v)
                    if l>1e-8:axes[side+limb]=(v/l).tolist()
        frames.append(dict(frame=i,seconds=i/fps,joints={k:y.tolist() for k,y in joints.items()},rigid_axes=axes,
                      missing=[k for k in names if k not in joints]))
    check(frames and any(f['joints'] for f in frames),'No reliable observations')
    return dict(format=typ,space={'alphapose':'pixels_y_down','rtmpose3d':'source_z_up_m','gem-x':'source_camera_xyz'}[typ],
                fps=fps,frames=frames,role='observations only, no inferred twist or root depth')

def silhouette(mask,steps=180):
    # A differentiable, rotated soft ellipse. Hold the checkerboard subset out of updates.
    if mask.ndim==3:mask=mask[:,:,3] if mask.shape[2]==4 else cv.cvtColor(mask,cv.COLOR_BGR2GRAY)
    h,w=mask.shape
    m=(cv.resize(mask.astype(np.float32),(96,96),interpolation=cv.INTER_AREA)>127).astype(float)
    check(.002<m.mean()<.95,'Use a nonempty isolated 8-bit white mask')
    Y,X=(np.indices(m.shape)+.5)/96
    fit=(np.indices(m.shape).sum(0)%5)!=0
    a=m*fit
    par=np.array([(a*X).sum()/a.sum(),(a*Y).sum()/a.sum(),np.log(.24),np.log(.24),.06])
    v=np.zeros(5);s=np.zeros(5)
    for step in range(steps+1):
        cx,cy,lx,ly,t=par
        c,b=np.cos(t),np.sin(t);rx,ry=np.exp([lx,ly])
        x=c*(X-cx)+b*(Y-cy);y=-b*(X-cx)+c*(Y-cy)
        f=1-(x/rx)**2-(y/ry)**2
        pred=1/(1+np.exp(np.clip(-10*f,-55,55)))
        if step==steps:break
        # Derivative of binary cross entropy through the soft boundary.
        residual=10*(pred-m)*fit
        grad=np.array([(residual*g).sum()/fit.sum() for g in
            (2*(c*x/rx**2-b*y/ry**2),2*(b*x/rx**2+c*y/ry**2),2*(x/rx)**2,
            2*(y/ry)**2,2*x*y*(1/ry**2-1/rx**2))])
        v=.9*v+.1*grad;s=.999*s+.001*grad**2
        par-=.027*(v/(1-.9**(step+1)))/(np.sqrt(s/(1-.999**(step+1)))+1e-8)
        par[:2]=np.clip(par[:2],0,1);par[2:4]=np.clip(par[2:4],-4.5,.2)
    def iou(q):
        return float((((pred>=.5)&(m>0))&q).sum()/max(1,(((pred>=.5)|(m>0))&q).sum()))
    return dict(center_px=[cx*w,cy*h],radii_uv=[rx,ry],rotation_uv_rad=t,fit_iou=iou(fit),
                check_iou=iou(~fit),model='soft ellipse in normalized image space',size=[w,h])

def effect(job):
    rows=[];size=None
    for i,f in enumerate(job['masks']):
        im=cv.imread(f,cv.IMREAD_GRAYSCALE)
        check(im is not None and (size is None or im.shape==size),'Missing mask or shape mismatch')
        size=im.shape;y,x=np.where(im>127)
        rows.append(dict(frame=i,seconds=i/job['fps'],area=len(x),center_px=[float(x.mean()),float(y.mean())] if len(x) else None,
                    radius_px=float(np.percentile(np.hypot(x-x.mean(),y-y.mean()),95)) if len(x) else 0))
    live=[r for r in rows if r['area']>=job.get('min_area',8)]
    check(live and job['fps']>0,'No visible effect or invalid rate')
    return dict(onset=live[0]['frame'],peak_area=max(live,key=lambda r:r['area'])['frame'],end=live[-1]['frame'],frames=rows)

if __name__=='__main__':
    funcs={'camera':solve,'track':track,'calibrate':calibrate,'pose':pose,'effect':effect}
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('task',choices=[*funcs,'scan','silhouette']);p.add_argument('input');p.add_argument('output')
    a=p.parse_args()
    if a.task=='scan':out=scan(a.input)
    elif a.task=='silhouette':
        im=cv.imread(a.input,cv.IMREAD_UNCHANGED);check(im is not None,'Mask unreadable')
        out=silhouette(im)
    else:out=funcs[a.task](read(a.input))
    save(a.output,out)
