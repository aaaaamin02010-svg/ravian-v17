"""Fail closed for new commercial inputs; approval is evidence, not legal certification."""
import hashlib
from pathlib import Path
ALLOWED={"CC0-1.0","CC-BY-4.0","MIT","BSD-2-Clause","BSD-3-Clause","Apache-2.0","OWNED","WRITTEN-PERMISSION"}
def check(data, root):
    issues=[]; approved=[]
    rows=data.get("entries",[])
    if not rows:issues.append("No entries")
    seen=set()
    for r in rows:
        path=r.get("file","")
        reasons=[]
        try:
            p=(root/path).resolve()
            if not p.is_relative_to(root.resolve()) or not p.is_file():raise ValueError()
            if hashlib.sha256(p.read_bytes()).hexdigest()!=r.get("sha256"):reasons.append("hash mismatch")
        except (ValueError,OSError):reasons.append("unavailable or out-of-scope file")
        if path in seen:reasons.append("duplicate entry")
        seen.add(path)
        if r.get("license") not in ALLOWED:reasons.append("unapproved license; research/unknown/NC excluded")
        for field in ("source","credit","license_evidence","reviewer","review_date"):
            if not isinstance(r.get(field),str) or not r[field].strip():reasons.append("missing "+field)
        if r.get("commercial_use_confirmed") is not True:reasons.append("commercial use not reviewed")
        if r.get("obligations_recorded") is not True:reasons.append("attribution/notice/other obligations not recorded")
        if reasons:issues.append({"file":path,"reasons":reasons})
        else:approved.append(path)
    return {"eligible":not issues,"approved":approved,"issues":issues,"scope":"manifest integrity and recorded human review, not a determination of legal rights"}
