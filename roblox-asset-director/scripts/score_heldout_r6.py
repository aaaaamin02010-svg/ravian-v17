#!/usr/bin/env python3
"""Score render-space R6 landmarks against independently withheld annotations."""
import argparse
import csv
import json
import math
import statistics
from pathlib import Path

LANES = {'head','torso','foot_left_image','foot_right_image','hand_left_image','hand_right_image'}

def read_rows(path, width, height, kind):
    out = {}
    with Path(path).open(newline='', encoding='utf-8-sig') as f:
        rows = csv.DictReader(f)
        needed = {'frame','landmark','x','y'}
        if kind == 'reference':
            needed |= {'status','uncertainty_px'}
        if not needed <= set(rows.fieldnames or []):
            raise ValueError(f'{kind} missing required columns: {needed}')
        for r in rows:
            key = (int(r['frame']), r['landmark'].strip())
            if key[0] < 0 or key[1] not in LANES or key in out:
                raise ValueError(f'{kind}: invalid or duplicate {key}')
            status = r.get('status','predicted').strip().lower()
            if kind == 'reference' and status not in {'clear','inferred','obscured'}:
                raise ValueError(f'{kind}: unexpected status {status}')
            if (r['x'].strip() == '') != (r['y'].strip() == ''):
                raise ValueError(f'{kind}: half-specified point {key}')
            xy = tuple(float(r[t]) for t in ('x','y')) if r['x'].strip() else None
            if xy and not (0 <= xy[0] < width and 0 <= xy[1] < height):
                raise ValueError(f'{kind}: point outside registered image {key} {xy}')
            uncertainty = r.get('uncertainty_px','').strip()
            u = float(uncertainty) if uncertainty else None
            if kind == 'reference' and status == 'clear' and (xy is None or u is None or not math.isfinite(u) or u < 0):
                raise ValueError(f'{kind}: clear needs a point and finite uncertainty {key}')
            out[key] = (status,xy,u)
    return out

def summarize(errors, n, scale):
    return dict(expected=n, scored=len(errors), coverage=round(len(errors)/n,4) if n else None,
                mean_px=round(statistics.mean(errors),3) if errors else None,
                median_px=round(statistics.median(errors),3) if errors else None,
                mean_pct_character_height=round(100*statistics.mean(errors)/scale,3) if errors else None)

def score(ref, variants, height, held):
    if not math.isfinite(height) or height <= 0:
        raise ValueError('character height must be fixed, finite and positive')
    if not held or set(held) != {f for f,_ in ref}:
        raise ValueError('declared withheld frames must match reference rows exactly')
    clear = {key:(xy,u) for key,(s,xy,u) in ref.items() if s=='clear'}
    if not clear:
        raise ValueError('zero clear observations')
    results = {}
    all_missing = set()
    for name,pred in variants.items():
        errs = {}
        for key,(xy,u) in clear.items():
            dest = pred.get(key,(None,None,None))[1]
            if dest is None:
                all_missing.add(key)
                continue
            errs[key] = math.dist(xy, dest)
        results[name] = {
            **summarize(list(errs.values()),len(clear),height),
            'by_landmark': {lane:summarize([e for k,e in errs.items() if k[1]==lane],
                                           sum(k[1]==lane for k in clear),height)
                            for lane in sorted(LANES)},
            'details': [{'frame':k[0],'landmark':k[1], 'error_px':round(errs[k],3) if k in errs else None,
                         'annotation_uncertainty_px':clear[k][1]} for k in sorted(clear)]}
    common = set(clear)-all_missing
    return {'heldout_frames':sorted(held),'clear_annotations':len(clear),'all_annotations':len(ref),
            'annotations_by_status':{s:sum(row[0]==s for row in ref.values()) for s in ('clear','inferred','obscured')},
            'fixed_character_height_px':height,'variants':results,
            'common_clear_annotations':len(common),
            'complete_match_coverage':len(common)==len(clear),
            'note':'2D landmark error only, not a fidelity percentage. Annotation uncertainty is descriptive, not an error discount.'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference')
    p.add_argument('--variant', nargs=2, action='append', metavar=('NAME','PREDICTIONS'),required=True)
    p.add_argument('--width',type=int,required=True)
    p.add_argument('--height',type=int,required=True)
    p.add_argument('--character-height',type=float,required=True)
    p.add_argument('--heldout',nargs='+',type=int,required=True)
    p.add_argument('-o','--output',type=Path,required=True)
    a=p.parse_args()
    try:
        if a.width<=0 or a.height<=0 or len(dict(a.variant))!=len(a.variant):
            raise ValueError('image dimensions and unique names required')
        r=score(read_rows(a.reference,a.width,a.height,'reference'),
                {n:read_rows(f,a.width,a.height,'prediction') for n,f in a.variant},
                a.character_height,a.heldout)
        a.output.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    except (OSError,ValueError) as e:
        p.error(str(e))
    return 0 if r['complete_match_coverage'] else 1

if __name__ == '__main__':
    raise SystemExit(main())
