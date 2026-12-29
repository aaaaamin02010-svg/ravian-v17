"""Freeze reference observations in a manifest. Recompute both candidates on identical evidence."""
from pathlib import Path
import math,sys,json,hashlib
def check(ok,msg):
    if not ok:raise ValueError(msg)
def unique(pairs):
    result=dict(pairs)
    check(len(result)==len(pairs),'Duplicate key')
    return result
def read(path):return json.loads(Path(path).read_text('utf-8-sig'),object_pairs_hook=unique)
def number(v):
    check(type(v) in (float,int) and math.isfinite(v),'Invalid measurement')
    return float(v)
def vector(a):
    check(type(a)==list and len(a) in (2,3),'Expected XY or XYZ')
    return [number(v) for v in a]
def compare(plan,before,after):
    all_cases=plan['cases']; groups={};records=[];lost=[];improved=[];failed=[]
    check(all_cases and set(all_cases)==set(before)==set(after),'Different case coverage')
    for name,c in all_cases.items():
        split=c['split'];grp=c['clip']
        check(split in ('fit','check','holdout') and grp and groups.setdefault(grp,split)==split,'Split leakage')
        check(set(c['checks'])==set(before[name])==set(after[name]) and c['checks'],'Missing or extra measurements')
        for k,rule in c['checks'].items():
            def error(seq):
                target=rule['ref']
                if rule['metric']=='event':
                    return abs(number(seq)-number(target))
                check(type(seq)==list and len(seq)==len(target)>0,'Coverage changed '+k)
                if rule['metric']=='trajectory':
                    return max(math.dist(vector(x),vector(y)) for x,y in zip(seq,target))
                if rule['metric']=='plant':
                    check(len(seq)>=2,'Need a plant span')
                    return max(math.dist(vector(p),vector(target[0])) for p in seq)
                raise ValueError('Unknown metric')
            old=error(before[name][k]);new=error(after[name][k])
            tol=number(rule['limit']);slack=number(rule.get('slack',0))
            check(tol>=0 and slack>=0,'Invalid limit')
            ident=name+'/'+k
            if new>tol:failed.append(ident)
            if (old<=tol<new or new>old+slack):lost.append(ident)
            if split!='fit' and new+slack<old:improved.append(ident)
            records.append(dict(case=ident,group=grp,split=split,old=old,new=new,limit=tol))
    check(set(groups.values())=={'fit','check','holdout'},'Use independent clips for all three splits')
    accept=bool(improved and not lost and not failed)
    return dict(decision='accept' if accept else 'keep baseline',lost=lost,failed=failed,improved=improved,report=records)
if __name__=='__main__':
    if len(sys.argv)!=4:raise SystemExit('review.py plan.json baseline.json candidate.json')
    result=compare(*(read(p) for p in sys.argv[1:]))
    result['sha256']={Path(p).name:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in sys.argv[1:]}
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['decision']=='accept' else 2)
