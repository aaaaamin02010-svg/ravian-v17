#!/usr/bin/env python3
"""Measure two pre-registered silhouettes. No auto-alignment, scale, or inferred depth."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

def mask(path, channel='luma'):
    with Image.open(path) as im:
        if im.width*im.height>16_000_000:
            raise ValueError('Mask canvas exceeds 16 megapixels.')
        if channel=='alpha':
            a=np.asarray(im.convert('RGBA').getchannel('A'))
        else:
            a=np.asarray(im.convert('L'))
        return a>=128

def box(a):
    ys,xs=np.nonzero(a)
    return [int(xs.min()),int(ys.min()),int(xs.max())+1,int(ys.max())+1]

def perimeter(a):
    return a & ~cv2.erode(a.astype('uint8'),np.ones((3,3),dtype='uint8'),
                         borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)

def compare(ref,made):
    if ref.shape!=made.shape or ref.ndim!=2:
        raise ValueError('Provide same-size masks with the exact same crop and registration.')
    for a in (ref,made):
        if not a.any() or a.all(): raise ValueError('A mask has no useful foreground and background.')
    inter=ref&made; extra=made&~ref; missed=ref&~made
    r=perimeter(ref); m=perimeter(made)
    dt=lambda edge: cv2.distanceTransform((~edge).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    err=np.concatenate((dt(r)[m],dt(m)[r]))
    b0,b1=box(ref),box(made)
    s={'shape_wh':list(reversed(ref.shape)),'intersection_px':int(inter.sum()),'union_px':int((ref|made).sum()),
       'reference_only_px':int(missed.sum()),'candidate_only_px':int(extra.sum()),'reference_box_xyxy':b0,'candidate_box_xyxy':b1,
       'iou':round(float(inter.sum()/(ref|made).sum()),5),'edge_mean_px':round(float(err.mean()),3),
       'edge_p95_px':round(float(np.percentile(err,95)),3),
       'scope':'One registered view; silhouette only. No registration, hidden depth, color, or overall fidelity inferred.'}
    overlay=np.full((*ref.shape,3),(16,24,40),dtype='uint8')
    overlay[inter]=(204,210,222); overlay[extra]=(226,112,181); overlay[missed]=(83,208,226)
    return s,overlay

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference',type=Path); p.add_argument('candidate',type=Path)
    p.add_argument('--reference-channel',choices=['luma','alpha'],default='luma')
    p.add_argument('--candidate-channel',choices=['luma','alpha'],default='luma')
    p.add_argument('--report',type=Path,required=True); p.add_argument('--overlay',type=Path,required=True)
    a=p.parse_args()
    try:
        if a.overlay.resolve()==a.report.resolve() or any(f.exists() for f in (a.overlay,a.report)):
            raise ValueError('Use two new output files.')
        info,ov=compare(mask(a.reference,a.reference_channel),mask(a.candidate,a.candidate_channel))
        with a.overlay.open('xb') as f: Image.fromarray(ov).save(f,format='PNG')
        with a.report.open('x',encoding='utf-8') as f: json.dump(info,f,indent=2);f.write('\n')
        print(json.dumps(info))
    except (OSError,ValueError) as e:p.error(str(e))

if __name__=='__main__':main()
