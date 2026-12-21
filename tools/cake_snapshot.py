"""Supervisor-only. Extract constants without importing or executing any legacy modules."""
import ast
from collections import Counter
from contextlib import closing
import json
import hashlib
from pathlib import Path, PureWindowsPath
import re
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
from studio.offline.compiler import digest, fields, graph, render


LAB=ROOT.parent/"colab"
BACKUP=ROOT.parent/"remote_backup"
OUT=LAB/"pilot_out"
PRIVATE=ROOT/"storage/offline"
ROOTS={"input":BACKUP/"input","output":BACKUP/"output","pilot":OUT}
DRIVER=LAB/"pilot_06_cake13.py"
DRAFT=BACKUP/"ol_group/holi_script/prompts_trial_cake_v13.txt"
ROLES=BACKUP/"ol_group/night_script/chars.py"


def resolve(root, rel):
    name=PureWindowsPath(rel)
    if root not in ROOTS or name.anchor or ".." in name.parts or ":" in rel:
        raise ValueError("非法路径")
    base=ROOTS[root].resolve()
    dst=base.joinpath(*name.parts).resolve()
    if not dst.is_relative_to(base):
        raise ValueError("路径越界")
    return dst


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def assignments(path):
    return {stmt.targets[0].id:stmt.value for stmt in ast.parse(path.read_text("utf-8-sig")).body
            if isinstance(stmt,ast.Assign) and isinstance(stmt.targets[0],ast.Name)}


def literal(nodes, *names):
    return {name:ast.literal_eval(nodes[name]) for name in names}


def parse_draft(text):
    result={}
    for name,cn in (("head","公共头部"),("negative","公共负面"),("tail","公共后缀")):
        result[name]=re.search(cn+r"：\s*\n(.+)",text).group(1).strip()
    result["constants"]=dict(re.findall(r"^\s+([A-Z][A-Z0-9_]{1,9})\s*=\s*(.+?)\s*$",text,re.M))
    marks=list(re.finditer(r"^【(\d{2})\s+([^】]+)】",text,re.M))
    shots={}
    for i,mark in enumerate(marks):
        code=mark[1]
        if code in shots:
            raise ValueError("原稿镜号重复")
        block=text[mark.end():marks[i+1].start() if i+1<len(marks) else None]
        block=re.sub(r"^\s*〔[^〕]*〕","",block)
        extra=re.search(r"负面追加：(.+)",block)
        lines=block[:extra.start()] if extra else block
        body=" ".join(line.strip() for line in lines.splitlines()
                      if line.strip() and not line.startswith(("──","══")) and "姿势图" not in line)
        shots[code]=dict(code=code,title=mark[2].strip(),body=body,extra=extra[1].strip() if extra else "")
    if not shots:
        raise ValueError("原稿没有分镜")
    return dict(result,shots=shots)


def read_reviews():
    db=ROOT.parent/"imgviewer/gallery.db"
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("pragma query_only=ON")
        rows=conn.execute("select shot_id,status,revision from sb_shots where project_id=?",("cake13",))
        return {s.removeprefix("S"):(status,rev) for s,status,rev in rows}


def snapshot():
    nodes=assignments(DRIVER)
    main=LAB/"pilot_03_onsen_ab.py"
    control=LAB/"pilot_04_qwen_lora.py"
    source=parse_draft(DRAFT.read_text("utf-8-sig"))
    source["schema_version"]=1
    source["sources"]={p.name:sha(p) for p in [DRIVER,DRAFT,ROLES,main,control]}
    source.update(literal(nodes,"OUTFIT","BLUE_ARMS","TOPC_BLUEFIX","DRY_TAIL","WET_TAIL","CN_STRENGTH","SKEL_ALIAS"))
    source["LIQ_SHOTS"]=sorted(ast.literal_eval(nodes["LIQ_SHOTS"]))
    source["models"]=literal(assignments(main),"UNet","CLIP","VAE","LORA6","SIGMAS")
    source["models"].update(literal(assignments(control),"CN_SKEL"))
    source["assets"]={}
    def asset(kind,root,rel):
        path=resolve(root,rel)
        address=root+"/"+rel
        source["assets"][address]=dict(kind=kind,root=root,rel=rel,sha256=sha(path) if path.is_file() else None)
        return address
    roles=ast.literal_eval(assignments(ROLES)["CHARS"])
    source["characters"]=ast.literal_eval(nodes["CAKE_CHARS"])
    for code,r in source["characters"].items():
        r["hair"]=roles[code]["hair"]
        r["asset"]=asset("face","input",r["face"])
    paths={"P12":("output","OLCake12P/"),"P11":("output","OLCake11/"),"P12M":("output","OLCake12/"),"PIN":("input","")}
    donors={}
    for key,value in zip(nodes["CN_SRC"].keys,nodes["CN_SRC"].values):
        if not isinstance(value,ast.Call) or ast.unparse(value.func)!="os.path.join" or len(value.args)!=2:
            raise ValueError("未知参考图表达式")
        root,folder=paths[value.args[0].id]
        donors[ast.literal_eval(key)]=asset("pose_ref",root,folder+ast.literal_eval(value.args[1]))
    reviews=read_reviews()
    dropped=ast.literal_eval(nodes["DROP"])
    source["review_only"]=sorted(set(reviews)-set(source["shots"]))
    for code,s in source["shots"].items():
        status,rev=reviews.get(code,("pending",0))
        alias=source["SKEL_ALIAS"].get(code,code)
        skel="skel13_"+alias+".png" if code in donors else None
        ref=None
        if skel:
            candidates=sorted((OUT/"CAKE13-SKEL").glob("skel13_"+alias+"_*.png"))
            if len(candidates)==1:
                ref=asset("skeleton","pilot","CAKE13-SKEL/"+candidates[0].name)
        s.update(status=status,review_revision=rev,dropped=code in dropped,donor=donors.get(code),
                 skeleton=skel,control=ref,conflict=code in dropped and status=="approved")
    return source


def audit(source):
    from studio.offline.png import read_prompt
    reports={}
    for path in sorted(LAB.glob("pilot_06_cake13*.jsonl")):
        suffix=path.stem[len("pilot_06_cake13"):]
        if not re.fullmatch(r"(?:-0[1-8])?(?:_[a-z0-9]+)?",suffix):
            raise ValueError("未登记批次")
        batch="CAKE13"+{"_max":"M","_plus":"P","_apronfront":"afront","_apronback":"aback"}.get(suffix,suffix.replace("_",""))
        char=suffix[1:3] if suffix.startswith("-") else "04"
        role=source["characters"][char]
        counts=Counter()
        differences=Counter()
        records=[]
        for number,line in enumerate(path.read_text("utf-8-sig").splitlines(),1):
            if not line.strip():
                continue
            try:
                row=json.loads(line)
                code=row["shot"]
                shot=source["shots"][code]
                slot=row["slot"]
                seed=role["seed"]+int(code)+slot
                if type(slot) is not int or row["arm"] not in ("CN","A"):
                    raise ValueError
            except (ValueError,KeyError,TypeError):
                counts["invalid"]+=1
                continue
            rec=dict(line=number,code=code,slot=slot,seed=row["seed"],arm=row["arm"],success=row.get("status")=="success")
            records.append(rec)
            if not rec["success"]:
                counts["failed"]+=1
                continue
            counts["success"]+=1
            if seed!=row["seed"]:
                counts["seed_error"]+=1
            if not row.get("files") or len(row["files"])!=1:
                counts["ambiguous"]+=1
                continue
            rel=row["files"][0]
            if not rel.startswith(batch+"/") or not rel.endswith(".png"):
                counts["bad_path"]+=1
                continue
            try:
                actual=read_prompt(resolve("pilot",rel))
            except (OSError, ValueError):
                counts["unreadable"]+=1
                continue
            prompt,neg=render(source,code,char)
            prefix=f"{batch}/OLCake13-{char}-S{code}-s{seed}"
            expected=graph(source["models"],role["face"],prompt,neg,seed,prefix,shot["skeleton"],source["CN_STRENGTH"])
            # ComfyUI adds runtime-only input checksums; verify them separately.
            for node,asset_key in (("20",role["asset"]),("22",shot["control"])):
                if node not in expected or not asset_key:
                    continue
                checksum=source["assets"][asset_key]["sha256"]
                expected[node]["is_changed"]=[checksum]
            diff=list(fields(expected,actual))
            if not [k for k in diff if not k.endswith(".is_changed")]:
                counts["api_match"]+=1
            if not [k for k in diff if k.endswith(".is_changed")]:
                counts["asset_match"]+=1
            if any(k.endswith("inputs.prompt") for k in diff):
                counts["prompt_diff"]+=1
            rec.update(graph_hash=digest(actual),differences=diff)
            counts["compared"]+=1
            if not diff:
                counts["exact"]+=1
            differences.update(diff)
        reports[batch]=dict(char=char,counts=dict(counts),differences=dict(differences),records=records,log_sha=sha(path))
    return reports


def summary(data):
    shots=data["shots"]
    batches=data["batches"]
    return dict(shots=len(shots),approved=sum(s["status"]=="approved" for s in shots.values()),
        conflicts=sorted(k for k,s in shots.items() if s["conflict"]),
        eligible=sum(s["status"]=="approved" and not s["dropped"] for s in shots.values()),
        missing=[k for k,v in data["assets"].items() if not v["sha256"]],
        assets=len(data["assets"]),roles=len(data["characters"]),batches=len(batches),
        counts=dict(sum((Counter(b["counts"]) for b in batches.values()),Counter())))


if __name__=="__main__":
    source=snapshot()
    source["batches"]=audit(source)
    print(summary(source))
    for name,b in source["batches"].items():
        print(name,b["counts"],b["differences"])
    if "--freeze" in sys.argv:
        PRIVATE.mkdir(parents=True,exist_ok=True)
        key=digest(source)
        target=PRIVATE/(key+".json")
        if not target.exists():
            temp=target.with_suffix(".tmp")
            temp.write_text(json.dumps(source,ensure_ascii=False),encoding="utf-8")
            temp.replace(target)
        print("snapshot",key)

