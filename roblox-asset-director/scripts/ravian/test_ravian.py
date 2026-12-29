"""Run with a Python environment that has NumPy and OpenCV."""
import json,unittest,uuid
from contextlib import contextmanager
from pathlib import Path
from measure import np,cv,solve,track,scan,pose,silhouette,calibrate,effect,read,save
from review import compare
from find import find
root=Path(__file__).resolve().parents[2]

@contextmanager
def temporary():
    scratch=Path.cwd()/('.ravian-test-'+uuid.uuid4().hex)
    scratch.mkdir()
    try:yield scratch
    finally:
        for p in scratch.iterdir():
            if p.is_file():p.unlink()
        scratch.rmdir()

def rig():
    k=[[520.,0,320],[0,520.,240],[0,0,1]]
    xyz=np.array([[x,y,(x+y)%3*.55] for y in (-2,0,2) for x in (-3,-1,1,3)],float)
    uv=cv.projectPoints(xyz,np.array([.12,-.09,.04]),np.array([0.,0.,8.]),np.array(k),None)[0].reshape(-1,2)
    return dict(K=k,size=[640,480],guard=[2,8,11],world=xyz.tolist(),pixels=uv.tolist())
def synthetic(where):
    where.mkdir(exist_ok=True)
    d=rig()
    im=np.zeros((480,640,3),np.uint8)
    for x,y in d['pixels']:cv.circle(im,(round(x),round(y)),6,(255,255,255),-1)
    f=where/'track.avi'
    writer=cv.VideoWriter(str(f),cv.VideoWriter_fourcc(*'MJPG'),30.,(640,480))
    for i in range(8):writer.write(np.roll(im,i,axis=1))
    writer.release()
    d['video']=str(f)
    return d
class TestRavian(unittest.TestCase):
    def test_camera(self):
        d=rig();self.assertLess(solve(d)['guard_max_px'],1e-3)
    def test_outlier(self):
        d=rig();d['pixels'][4][0]+=60
        self.assertNotIn(4,solve(d)['inliers'])
    def test_bad_holdout(self):
        d=rig();d['pixels'][2][1]+=60
        with self.assertRaises(ValueError):solve(d)
    def test_flat_camera(self):
        d=rig()
        for row in d['world']:row[2]=0
        with self.assertRaises(ValueError):solve(d)
    def test_flow(self):
        with temporary() as tmp:
            d=synthetic(Path(tmp))
            self.assertEqual(len(scan(d['video'])['frames']),8)
            m=track(d)['frames']
            self.assertEqual(len(m),8)
            self.assertLess(max(x['guard_max_px'] for x in m),1)
            d['cuts']=[4]
            with self.assertRaises(ValueError):track(d)
    def test_grid(self):
        with temporary() as tmp:
            pts=[];base=np.kron((np.indices((6,9)).sum(0)%2).astype(np.uint8),np.full((40,40),255,np.uint8))
            board=np.array([[-4.5,-3,0],[4.5,-3,0],[4.5,3,0],[-4.5,3,0]])
            for i in range(8):
                uv=cv.projectPoints(board,np.array([.27*np.cos(i),.32*np.sin(i),.04*i]),np.array([0.,0.,10.+i*.2]),np.array(rig()['K']),None)[0]
                H=cv.getPerspectiveTransform(np.float32([[0,0],[360,0],[360,240],[0,240]]),uv.astype('float32'))
                path=str(Path(tmp)/f'{i}.png');pts.append(path)
                cv.imwrite(path,cv.warpPerspective(base,H,(640,480),borderValue=160))
            self.assertAlmostEqual(calibrate(dict(grid=[8,5],images=pts,square=1))['K'][0][0],520,delta=15)
    def test_rtm(self):
        row=dict(frame=0,keypoints_3d=np.arange(399).reshape(133,3).tolist(),scores=[1]*133)
        row['scores'][9]=.1
        f=pose(dict(format='rtmpose3d',fps=30,frames=[row]))['frames'][0]
        self.assertNotIn('left_arm',f['rigid_axes'])
        self.assertIn('right_palm',f['joints'])
    def test_alpha(self):
        f=pose(dict(format='alphapose',fps=30,frames=[dict(frame=1,keypoints=[10,20,.9]*17)]))
        self.assertEqual(f['frames'][0]['joints']['hip_center'],[10,20])
    def test_gem(self):
        f=pose(dict(format='gem-x',fps=30,labels=['left_wrist'],frames=[dict(frame=1,joints_camera=[[1,2,3]],scores=[.8])]))
        self.assertEqual(f['space'],'source_camera_xyz')
    def test_fit(self):
        im=cv.ellipse(np.zeros((240,320),np.uint8),(170,125),(72,34),32,0,360,255,-1)
        self.assertGreater(silhouette(im)['check_iou'],.93)
    def test_blank(self):
        with self.assertRaises(ValueError):silhouette(np.zeros((60,80),np.uint8))
    def test_effect(self):
        with temporary() as tmp:
            masks=[]
            for i,r in enumerate([0,10,18,6,0]):
                im=np.zeros((64,64),np.uint8);cv.circle(im,(30,30),r,255,-1)
                masks.append(str(Path(tmp)/f'{i}.png'));cv.imwrite(masks[-1],im)
            f=effect(dict(fps=30,masks=masks))
            self.assertEqual([f[k] for k in ['onset','peak_area','end']],[1,2,3])
    def test_gate(self):
        e=root/'Examples'
        p,b,c,bad=[read(e/(x+'.json')) for x in ['plan','before','after','slip']]
        self.assertEqual(compare(p,b,c)['decision'],'accept')
        self.assertEqual(compare(p,b,bad)['decision'],'keep baseline')
        bad['C']['sole']=c['C']['sole'];bad['C']['release']=15
        self.assertIn('C/release',compare(p,b,bad)['lost'])
        bad['C'].pop('release')
        with self.assertRaises(ValueError):compare(p,b,bad)
    def test_leak(self):
        p=read(root/'Examples/plan.json');b=read(root/'Examples/before.json')
        p['cases']['C']['clip']=p['cases']['A']['clip']
        with self.assertRaises(ValueError):compare(p,b,b)
    @unittest.skipUnless((find.__globals__["root"]/".index/public.db").exists(),"Local Ravian vault unavailable")
    def test_index(self):
        for q,k in [('Moon Crate Heave','r6'),('Pressure ring','vfx'),('Punch1','v16'),('flipbook','note'),('retarget','studio'),('Movement','link')]:
            self.assertTrue(find(q,k))
if __name__=='__main__':unittest.main(verbosity=2)
