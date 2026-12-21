"""Versioned offline workbooks. No provider, worker or legacy database imports."""
import json
import unicodedata
import re
from copy import deepcopy
from collections import Counter
from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from ..models import OfflineBook, OfflineVersion, OfflineBundle
from ..services import conflict
from .compiler import digest, render, graph, slots
from .assets import check_assets


def invalid(message):
    raise HttpError(422,message)


def source(key):
    if not re.fullmatch("[a-f0-9]{64}",key):
        invalid("快照编号无效。")
    try:
        data=json.loads((settings.OFFLINE_ROOT/(key+".json")).read_text("utf8"))
    except (OSError,ValueError):
        invalid("找不到有效快照。")
    if digest(data)!=key or data.get("schema_version")!=1:
        invalid("快照内容已变化，请重新核对。")
    return data


@transaction.atomic
def register(key):
    data=source(key)
    book,created=OfflineBook.objects.get_or_create(source_digest=key,parent_version=None,defaults={"name":"Cake13 · V13"})
    if created:
        char="03" if "03" in data["characters"] else sorted(data["characters"])[0]
        config=dict(schema_version=1,char=char,first=2,cap=4,strength=data["CN_STRENGTH"],
                    changes={},series="fresh",workflow={},prefix="",suffix="")
        OfflineVersion.objects.create(book=book,revision=1,config=config)
    return book


def clone(user,bid,body):
    parent,_=context(bid,body.expected_revision)
    name=unicodedata.normalize("NFKC",body.name).strip()
    key=name.casefold()
    if (not name or len(name)>48 or OfflineBook.objects.filter(normalized_name=key).exists()
            or OfflineBook.objects.filter(name__iexact=name).exists()):
        invalid("请使用尚未占用的项目名称。")
    copy=OfflineBook.objects.create(name=name,normalized_name=key,parent_version=parent,
                                    source_digest=parent.book.source_digest)
    config=deepcopy(parent.config)
    config["series"]="fresh"
    OfflineVersion.objects.create(book=copy,revision=1,author=user,config=config)
    return dict(id=str(copy.id),revision=1)


def context(bid,expected=None):
    book=get_object_or_404(OfflineBook,pk=bid)
    if expected is not None and book.revision!=expected:
        conflict()
    version=book.versions.get(revision=book.revision)
    return version,source(book.source_digest)


def audit(data):
    counts=Counter()
    batches=[]
    for name,b in data["batches"].items():
        counts.update(b["counts"])
        issues=[dict(line=r["line"],code=r["code"],slot=r["slot"],arm=r["arm"],
                     fields=r.get("differences",["missing" if r["success"] else "failed"]))
                for r in b["records"] if r.get("differences") or not r.get("graph_hash")]
        batches.append(dict(name=name,char=b["char"],counts=b["counts"],differences=b["differences"],issues=issues))
    return dict(counts=dict(counts),batches=batches,
                conflicts=[k for k,s in data["shots"].items() if s["conflict"]])


def apply(data,config,code):
    item=deepcopy(data["shots"][code])
    item.update(config["changes"].get(code,{}))
    if item["dropped"]:
        item["status"]="drop"
    return item


def history(data,config,code):
    if config["series"]=="fresh":
        return []
    if config["char"]!="03":
        invalid("只有角色 03 的初批和补抽批次已核对关联。")
    entries={}
    for batch in ("CAKE13-03","CAKE13-03r1"):
        if batch not in data["batches"]:
            invalid("历史系列缺少批次。")
        for r in data["batches"][batch]["records"]:
            if r["code"]==code and r["success"]:
                if not r.get("graph_hash"):
                    invalid("历史产物缺失，无法确定已用额度。")
                entries[(r["arm"],r["slot"])]=r["slot"]
    return list(entries.values())


def view(version,data):
    book=version.book
    c=version.config
    shots=[]
    for code in data["shots"]:
        s=apply(data,c,code)
        s.update(previous=data["shots"][code]["status"],used=len(history(data,c,code)),
                 first=s.get("first",c["first"]),strength=s.get("strength",c["strength"]))
        shots.append(s)
    return dict(id=str(book.id),name=book.name,revision=version.revision,source_digest=book.source_digest,
        rules={k:v for k,v in c.items() if k in ("char","series","first","cap","strength","prefix","suffix")},
        characters=[dict(code=k,face=r["face"],look=r["look"],seed=r["seed"],
                         available=bool(data["assets"][r["asset"]]["sha256"])) for k,r in data["characters"].items()],
        assets=[dict(id=k,kind=v["kind"],sha256=v["sha256"]) for k,v in data["assets"].items()],
        models=data["models"],shots=shots,audit=audit(data),templates=list(c["workflow"]),
        versions=list(book.versions.order_by("-revision").values_list("revision",flat=True)[:100]),
        bundles=[dict(url=bundle_url(b),revision=b.version.revision,digest=b.digest)
                 for b in OfflineBundle.objects.filter(version__book=book).select_related("version").order_by("-created_at")[:20]])


def edit(user,bid,body):
    version,data=context(bid,body.expected_revision)
    book=version.book
    c=deepcopy(version.config)
    if body.restore is not None:
        if body.model_fields_set-{"request_id","expected_revision","restore"}:
            invalid("恢复版本不能同时修改内容。")
        c=book.versions.get(revision=body.restore).config if book.versions.filter(revision=body.restore).exists() else None
        if c is None:
            invalid("版本不存在。")
    else:
        for key in ("char","first","cap","strength","prefix","suffix","series"):
            if getattr(body,key) is not None:
                c[key]=getattr(body,key)
        if c["char"] not in data["characters"] or c["first"]>c["cap"]:
            invalid("角色不存在或首次张数超过上限。")
        if body.template and body.reset_templates:
            invalid("不能同时导入和重置模板。")
        if body.template:
            validate_template(data,body.template)
            c["workflow"][body.template.arm]=body.template.nodes
        if body.reset_templates:
            c["workflow"]={}
        seen=set()
        for patch in body.changes:
            code=patch.code
            if code in seen or code not in data["shots"]:
                invalid("镜号重复或不存在。")
            seen.add(code)
            raw=data["shots"][code]
            if raw["dropped"] and patch.status not in (None,"drop"):
                invalid("脚本已停用该镜，请先核对来源。")
            change=c["changes"].setdefault(code,{})
            before=apply(data,c,code)
            if patch.inherit:
                for key in ("strength","first","control","skeleton","donor"):
                    change.pop(key,None)
            if patch.pose is not None:
                if patch.pose=="text":
                    change.update(control=None,skeleton=None,donor=None)
                else:
                    other=data["shots"].get(patch.pose)
                    if not other or not other["control"] or other["dropped"]:
                        invalid("姿势没有可用骨架。")
                    for key in ("control","skeleton","donor"):
                        change[key]=other[key]
            for key in ("body","extra","first","strength","comment"):
                if getattr(patch,key) is not None:
                    change[key]=getattr(patch,key)
            after=apply(data,c,code)
            if patch.status is not None:
                change["status"]=patch.status
            if any(before.get(k)!=after.get(k) for k in ("body","extra","control","strength")):
                if patch.status=="approved":
                    invalid("改稿后请另行审核。")
                change["status"]="pending"
    for code in data["shots"]:
        s=apply(data,c,code)
        if s.get("first",c["first"])>c["cap"]:
            invalid("分镜张数超过项目上限。")
        if s["status"]=="approved" and not s["body"].strip():
            invalid("通过审核的镜头不可为空。")
        if len(history(data,c,code))>c["cap"]:
            invalid("单镜上限不能低于历史已用额度。")
    if not OfflineBook.objects.filter(pk=bid,revision=version.revision).update(revision=version.revision+1):
        conflict()
    new=OfflineVersion.objects.create(book=book,revision=version.revision+1,config=c,author=user)
    return dict(revision=new.revision)


def validate_template(data,template):
    skeleton="pose.png" if template.arm=="CN" else None
    standard=graph(data["models"],"face.png","text","",1,"prefix",skeleton,0.8)
    if set(template.nodes)!=set(standard):
        invalid("节点集合不符合当前工作流。")
    variable={"5":{"prompt","negative_prompt"},"7":{"noise_seed"},"13":{"filename_prefix"},
              "20":{"image"},"22":{"image"},"110":{"strength"}}
    for key,spec in standard.items():
        actual=template.nodes[key]
        if not isinstance(actual,dict) or actual.get("class_type")!=spec["class_type"]:
            invalid("节点类型不匹配。")
        inputs=actual.get("inputs")
        if not isinstance(inputs,dict) or set(inputs)!=set(spec["inputs"]):
            invalid("工作流节点缺少输入或含未知输入。")
        for field,value in spec["inputs"].items():
            if field in variable.get(key,set()):
                inputs[field]=value
            elif key=="6" and field=="cfg":
                if type(inputs[field]) not in (int,float) or not 0.1<=inputs[field]<=10:
                    invalid("CFG 超出范围。")
            elif inputs[field]!=value:
                invalid("模型、固定参数或节点连接不匹配。")
        template.nodes[key]={"class_type":spec["class_type"],"inputs":inputs}


def compile_plan(version,data):
    c=version.config
    char=c["char"]
    role=data["characters"][char]
    tasks=[]
    excluded=[]
    errors=[]
    inputs={}
    for code in data["shots"]:
        s=apply(data,c,code)
        if s["status"]!="approved":
            excluded.append(dict(code=code,reason="冲突停用" if s["conflict"] else s["status"]))
            continue
        required=[role["asset"]]
        if s["skeleton"]:
            required.extend([s["control"],s["donor"]])
        if any(not data["assets"].get(k,{}).get("sha256") for k in required):
            errors.append(f"S{code} 缺少输入素材")
            continue
        for key in required:
            inputs[key]=data["assets"][key]["sha256"]
        used=history(data,c,code)
        count=s.get("first",c["first"])
        if used and len(used)>=c["cap"]:
            excluded.append(dict(code=code,reason="额度已用完"))
            continue
        try:
            offsets=slots(used,count,c["cap"])
            text,neg=render(dict(data,shots={code:s}),code,char)
        except ValueError as exc:
            errors.append(f"S{code} {exc}")
            continue
        arm="CN" if s["skeleton"] else "A"
        for slot in offsets:
            seed=role["seed"]+int(code)+slot
            prefix=f"Studio/{version.book_id}/v{version.revision}/{char}-S{code}-s{seed}"
            strength=s.get("strength",c["strength"])
            nodes=graph(data["models"],role["face"],c["prefix"]+text+c["suffix"],neg,seed,prefix,s["skeleton"],strength)
            if arm in c["workflow"]:
                nodes["6"]["inputs"]["cfg"]=c["workflow"][arm]["6"]["inputs"]["cfg"]
            tasks.append(dict(code=code,char=char,slot=slot,seed=seed,arm=arm,graph=nodes,
                              inputs=required,used=len(used),strength=strength if arm=="CN" else None,
                              uploads={role["asset"]:role["face"],**({s["control"]:s["skeleton"]} if s["skeleton"] else {})},
                              review_revision=s.get("review_revision",0)))
    payload=dict(schema_version=1,mode="offline",book=str(version.book_id),revision=version.revision,
                 source_digest=version.book.source_digest,config_digest=digest(c),inputs=inputs,
                 series=c["series"],rules={k:c[k] for k in ("first","cap","strength","char")},
                 tasks=tasks,excluded=excluded,errors=errors)
    return dict(payload,digest=digest(payload))


def bundle_url(bundle):
    return f"/api/v1/offline/export/{bundle.id}"


def freeze(user,bid,body):
    version,data=context(bid,body.expected_revision)
    plan=compile_plan(version,data)
    if plan["digest"]!=body.digest:
        conflict()
    if plan["errors"] or not plan["tasks"]:
        invalid("存在阻断项或没有任务。")
    failures=check_assets(data,plan["inputs"],settings.OFFLINE_ASSET_ROOTS)
    if failures:
        raise HttpError(409,f"{len(failures)} 个登记素材已变化或缺失，冻结已取消，请重新核对快照。")
    bundle,_=OfflineBundle.objects.get_or_create(version=version,digest=body.digest,
                                                defaults={"author":user,"manifest":plan})
    return dict(url=bundle_url(bundle),digest=bundle.digest,count=len(plan["tasks"]))

