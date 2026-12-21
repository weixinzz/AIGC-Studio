from django.db.models import F, Max
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from .models import (SourceRef, Project, Deck, Cast, Shot, Quota, Run, Task, Intake,
                     Preview, ReviewGroup)
from .services import conflict, digest


def seed_history(group, row):
    ref = SourceRef.objects.get(namespace="replay", kind="group", target_id=group.pk)
    if row.get("orphan") or group.candidates.filter(task__isnull=False).exists():
        return
    if ref.link_state == "linked":
        ref.link_state = "matched"
        ref.save(update_fields=["link_state"])
    project, _ = Project.objects.get_or_create(normalized_name="replay", defaults={"name":"回放样本","budget":0})
    deck, _ = Deck.objects.get_or_create(project=project, key="01")
    shot = Shot.objects.create(deck=deck, code=group.key, anchor=ref.digest)
    face = group.candidates.get(ordinal=0).views.get(role="face").version
    cast, _ = Cast.objects.get_or_create(project=project, code="01", defaults={"character_version":face})
    quota = Quota.objects.create(project=project,deck=deck,cast=cast,shot=shot,series="fixture",
                                  used=len(row["arms"]),limit=5)
    run = Run.objects.create(kind="history", source_ref=ref, state="succeeded")
    for c in group.candidates.order_by("ordinal"):
        c.task = Task.objects.create(run=run, quota=quota, shot=shot, cast=cast, arm=c.key,
            slot=row["slots"][c.ordinal], seed=c.seed, state="succeeded",
            spec={"schema_version":1,"mode":"replay","anchor":ref.digest})
        c.save(update_fields=["task"])


def history(gid):
    group = get_object_or_404(ReviewGroup, pk=gid)
    source = group.candidates.filter(task__isnull=False).order_by("ordinal").first()
    q = source.task.quota if source else None
    return dict(title="S"+group.key,revision=group.revision,remaining=q.limit-q.used-q.reserved if q else 0,
                history=[dict(id=str(t.id),slot=t.slot,seed=str(t.seed),arm=t.arm,state=t.state,
                              original=t.parent_id is None) for t in
                         q.tasks.order_by("slot","arm","id")] if q else [])


def plan(group, source, count):
    q = source.quota
    reasons = []
    if q.project.state == "draft":
        from .models import ShotReview
        approved = ShotReview.objects.filter(shot=source.shot,revision=source.shot.revision,status="approved").exists()
        if not approved or not source.spec.get("approved_digest"):
            reasons.append("请先审核当前分镜。")
    elif q.project.state != "replay" or not source.run.source_ref_id or source.run.source_ref.link_state!="matched":
        reasons.append("来源未关联。")
    if (not group.candidates.filter(task=source).exists() or source.state!="succeeded"
            or source.op!="replay" or source.spec.get("mode")!="replay"
            or not source.shot.enabled or source.shot.anchor != source.spec.get("anchor")
            or q.shot_id != source.shot_id or q.cast_id != source.cast_id):
        reasons.append("来源无效或分镜已停用。")
    remaining = q.limit-q.used-q.reserved
    if count > remaining:
        reasons.append("已达抽卡上限，无法继续补抽。")
    last = q.tasks.aggregate(last=Max("slot"))["last"]
    slots = [last+1000*(i+1) for i in range(count)]
    stamp = digest([group.id,group.revision,source.id,source.seed,source.spec,source.shot.revision,
                    source.cast.character_version_id,q.project.budget,q.project.revision,q.used,q.reserved,q.limit,slots])
    return dict(slots=slots if not reasons else [],remaining=remaining,digest=stamp,blocked_reasons=reasons)


def preview(user, body):
    group = get_object_or_404(ReviewGroup, pk=body.group_id)
    if group.revision != body.expected_revision:
        conflict()
    source = get_object_or_404(Task, pk=body.source_task_id)
    result = plan(group, source, body.count)
    p = Preview.objects.create(group=group,actor=user,source=source,count=body.count,digest=result["digest"])
    return dict(preview_id=str(p.id),**result)


def confirm(user, body):
    p = get_object_or_404(Preview, actor=user,pk=body.preview_id)
    source = p.source
    result = plan(p.group,source,p.count)
    if (p.run_id or p.group.revision != body.expected_revision or body.digest != p.digest
            or result["digest"]!=p.digest or result["blocked_reasons"]):
        conflict()
    if not Quota.objects.filter(pk=source.quota_id,limit__gte=F("used")+F("reserved")+p.count
                               ).update(reserved=F("reserved")+p.count):
        conflict()
    p.run = Run.objects.create(kind="retry", parent=source.run, state="queued",source_ref=source.run.source_ref)
    for slot in result["slots"]:
        Task.objects.create(run=p.run,quota=source.quota,parent=source,shot=source.shot,
            cast=source.cast,arm=source.arm,slot=slot,seed=source.seed-source.slot+slot,
            spec={**source.spec, "approved_digest":p.digest},state="queued")
    p.save(update_fields=["run"])
    return dict(run_id=str(p.run.id),state="queued",task_count=p.count)


def serialize(run):
    return dict(id=str(run.id),parent_id=str(run.parent_id) if run.parent_id else None,
        kind=run.kind,state=run.state,tasks=[dict(id=str(t.id),slot=t.slot,seed=str(t.seed),
        state=t.state,attempts=len(t.attempts.all())) for t in sorted(run.tasks.all(),key=lambda t:t.slot)])


def pause(body):
    node, _ = Intake.objects.get_or_create(name="replay")
    if not Intake.objects.filter(pk=node.pk,revision=body.expected_revision).update(
            paused=body.paused,revision=F("revision")+1):
        conflict()
    return dict(paused=body.paused,revision=body.expected_revision+1)



def publish_replay(run_id):
    """Publish one review group per shot, reusing only existing fixture versions."""
    from .models import ReviewBatch, Candidate, CandidateView
    run = Run.objects.get(pk=run_id)
    if run.state != "succeeded":
        return
    tasks = list(run.tasks.select_related("shot","quota__project").order_by("shot__code","slot"))
    title = f"{tasks[0].quota.project.name} · {'补抽' if run.kind=='retry' else '首批'} · {str(run.id)[:8]}"
    batch = ReviewBatch.objects.create(legacy_key=str(run.id),title=title)
    templates = list(Candidate.objects.filter(group__batch__legacy_key="replay-01",group__key="04")
                     .order_by("ordinal").prefetch_related("views"))
    if not templates:
        raise ValueError("回放夹具缺失")
    groups = {}
    for t in tasks:
        if t.shot_id not in groups:
            groups[t.shot_id] = ReviewGroup.objects.create(batch=batch,key=t.shot.code,
                sort=100+int(t.shot.code),mode="ab")
        group = groups[t.shot_id]
        index = group.candidates.count()
        c = Candidate.objects.create(group=group,task=t,key=chr(65+index),seed=t.seed,ordinal=index)
        sample = templates[(t.slot//1000)%len(templates)]
        CandidateView.objects.bulk_create([CandidateView(candidate=c,role=v.role,version=v.version)
                                           for v in sample.views.all()])

