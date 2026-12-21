import unicodedata
from django.db.models import Max
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from .models import (Project, Deck, Cast, Binding, PresetVersion, Assignment, Shot, ShotReview,
                     PlanRevision, Run, Task, Quota, AssetVersion, CandidateView, ReviewGroup)
from .media import data_for
from .services import conflict, digest

ANGLES = {"A":"正面","B":"斜侧","C":"侧面"}


def samples(role="full"):
    return CandidateView.objects.filter(role=role,version__isnull=False,
        candidate__group__batch__legacy_key="replay-01").select_related(
        "candidate__group","version__asset").prefetch_related("version__locations").order_by(
        "candidate__group__key","candidate__ordinal","id")


def asset(v):
    return dict(id=str(v.version_id),name=f"S{v.candidate.group.key} · {v.candidate.key}",
                angle=ANGLES[v.candidate.key],
                url=f"/api/v1/media/{v.version_id}" if data_for(v.version) else None)


def available():
    return Project.objects.filter(state="draft").order_by("-created_at","id")


def checked(pid, rev):
    p = get_object_or_404(available(),pk=pid)
    if rev != p.revision:
        conflict()
    return p


def advance(p):
    if not Project.objects.filter(pk=p.pk, revision=p.revision).update(revision=p.revision+1):
        conflict()
    p.revision += 1
    return describe(p)


def rules(p, first, cap):
    if not 1 <= first <= cap <= 8:
        raise HttpError(422, "单镜上限须覆盖首次张数，最多 8 张。")
    preset = PresetVersion.objects.create(kind="sampling",key=str(p.id),revision=p.revision+1,
        body=dict(schema_version=1, first=first,cap=cap,retries=1,strength=0.8))
    Assignment.objects.update_or_create(project=p,scope_key="project:"+str(p.id),slot="sampling",
                                        defaults={"preset_version":preset})


def create(name):
    name = unicodedata.normalize("NFKC", name).strip()
    key = name.casefold()
    if not name or len(name)>32 or Project.objects.filter(normalized_name=key).exists():
        raise HttpError(422,"请输入未使用的项目名称。")
    templates = list(samples().filter(candidate__ordinal=0))
    face = samples("face").first()
    if not templates or not face:
        raise HttpError(422,"请先导入回放样本。")
    p = Project.objects.create(name=name,normalized_name=key,state="draft",budget=0)
    deck = Deck.objects.create(project=p,key="01")
    Cast.objects.create(project=p,code="01",character_version=face.version)
    for view in templates:
        Shot.objects.create(deck=deck,code=view.candidate.group.key,anchor=str(view.version_id))
    rules(p,2,4)
    return describe(p)


def describe(p):
    version = p.assignments.select_related("preset_version").get(slot="sampling").preset_version
    preset = version.body
    shots = []
    tasks = Task.objects.filter(shot__deck__project=p)
    occupied = set(tasks.values_list("shot_id",flat=True))
    for s in Shot.objects.filter(deck__project=p).prefetch_related("reviews").order_by("code"):
        review = next((r for r in s.reviews.all() if r.revision==s.revision),None)
        shots.append(dict(id=str(s.id),code=s.code,revision=s.revision,queued=s.id in occupied,
                     status=review.status if review else "pending",comment=review.comment if review else "",
                     url=f"/api/v1/media/{s.anchor}"))
    return dict(id=str(p.id),name=p.name,revision=p.revision,first=preset["first"],cap=preset["cap"],
                rule_version=version.revision,
                plan_count=PlanRevision.objects.filter(deck__project=p).count(),
                run_count=tasks.values("run_id").distinct().count(),
                group_count=ReviewGroup.objects.filter(candidates__task__shot__deck__project=p).distinct().count(),
                bindings=[str(b.asset_version_id) for b in p.bindings.order_by("ordinal")],
                shots=shots, queued=tasks.exclude(state__in=["succeeded","cancelled"]).count())


def bind(p, ids):
    allowed = {v.version_id for v in samples() if data_for(v.version)}
    if len(set(ids))!=len(ids) or set(ids)-allowed:
        raise HttpError(422,"素材重复或不可用。")
    p.bindings.filter(role="pose_ref").delete()
    Binding.objects.bulk_create([Binding(project=p,scope_key="project:"+str(p.id),role="pose_ref",
        ordinal=i,asset_version_id=vid) for i,vid in enumerate(ids)])
    return advance(p)


def review(user, sid, body):
    s = get_object_or_404(Shot,pk=sid,deck__project__state="draft")
    if s.revision!=body.expected_revision or s.task_set.exists():
        conflict()
    s.enabled = body.status!="drop"
    s.revision += 1
    s.save(update_fields=["enabled","revision"])
    ShotReview.objects.create(shot=s,revision=s.revision,status=body.status,comment=body.comment,author=user)
    return advance(s.deck.project)


def manifest(p):
    info = describe(p)
    for key in ("plan_count","run_count","group_count","queued"):
        info.pop(key)
    cast = Cast.objects.get(project=p)
    reasons = []
    if not info["bindings"]:
        reasons.append("请先绑定姿势参考。")
    inputs = [str(cast.character_version_id), *info["bindings"]]
    enabled = {str(s.id):s for s in Shot.objects.filter(deck__project=p,enabled=True)}
    for row in info["shots"]:
        ok = row["status"]=="approved" and row["id"] in enabled and not row["queued"]
        row["count"] = info["first"] if ok else 0
        if ok:
            inputs.append(enabled[row["id"]].anchor)
    versions = list(AssetVersion.objects.filter(pk__in=inputs).prefetch_related("locations").order_by("id"))
    if len(versions)!=len(set(inputs)) or not all(data_for(v) for v in versions):
        reasons.append("素材已变化，请检查绑定。")
    if reasons:
        for row in info["shots"]:
            row["count"]=0
    preset = p.assignments.get(slot="sampling").preset_version
    return dict(schema_version=1,project=info,inputs=inputs,sha256=[v.sha256 for v in versions],
                cast=str(cast.id),workflow={"mode":"replay","model":"fixture","seed_base":10000},
                rules=preset.body, preset_id=str(preset.id),budget=str(p.budget),blocked_reasons=reasons)


def preview(user,p):
    deck = Deck.objects.get(project=p)
    data = manifest(p)
    rev = (deck.plans.aggregate(last=Max("revision"))["last"] or 0)+1
    plan = PlanRevision.objects.create(deck=deck,revision=rev,manifest=data,digest=digest(data),author=user)
    rows = data["project"]["shots"]
    return dict(id=str(plan.id),digest=plan.digest,shots=rows,count=sum(r["count"] for r in rows),
                blocked_reasons=data["blocked_reasons"])


def confirm(user, pid, body):
    plan = get_object_or_404(PlanRevision,pk=pid,author=user)
    p = checked(plan.deck.project_id,body.expected_revision)
    if (plan.approved_digest or body.digest!=plan.digest or digest(plan.manifest)!=plan.digest
            or digest(manifest(p))!=plan.digest):
        conflict()
    rows = [r for r in plan.manifest["project"]["shots"] if r["count"]]
    if not rows:
        raise HttpError(422,"暂无可执行镜头。")
    plan.approved_digest = plan.digest
    plan.save(update_fields=["approved_digest"])
    run = Run.objects.create(plan=plan,kind="initial",state="queued")
    cast = Cast.objects.get(project=p)
    for row in rows:
        shot = Shot.objects.get(deck=plan.deck,pk=row["id"])
        q = Quota.objects.create(project=p,deck=plan.deck,shot=shot,cast=cast,series="initial",
                                 limit=plan.manifest["rules"]["cap"],reserved=row["count"])
        for i in range(row["count"]):
            Task.objects.create(run=run,shot=shot,cast=cast,quota=q,arm="A",slot=i*1000,
                seed=10000+int(shot.code)+i*1000,state="queued",
                spec=dict(schema_version=1,mode="replay",approved_digest=plan.digest,anchor=shot.anchor))
    advance(p)
    return dict(run_id=str(run.id),state=run.state,task_count=run.tasks.count())

