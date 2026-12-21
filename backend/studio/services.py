import json
from hashlib import sha256
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError
from .models import Request, ReviewGroup, Decision
from .media import data_for


def digest(body):
    return sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def conflict():
    raise HttpError(409, "内容已变化，请刷新后重试。")


@transaction.atomic
def write(user, operation, body, action):
    key = dict(actor=user, operation=operation, request_id=str(body.request_id))
    fingerprint = digest(body.model_dump(mode="json"))
    saved = Request.objects.filter(**key).first()
    if saved:
        if saved.body_hash != fingerprint:
            conflict()
        return saved.response
    result = action()
    Request.objects.create(**key, body_hash=fingerprint, response=result,
                           status=202 if operation=="confirm" or operation.startswith("approve:") else (201 if operation=="create" or operation.startswith("clone:") else 200))
    return result


def decision_json(d):
    return dict(id=str(d.id), revision=d.revision, verdict=d.verdict, comment=d.comment,
                candidate_id=str(d.candidate_id) if d.candidate_id else None)


def decide(user, gid, body):
    group = get_object_or_404(ReviewGroup, pk=gid)
    if group.revision != body.expected_revision:
        conflict()
    if ((body.verdict == "pick") != bool(body.candidate_id) or
            body.candidate_id and not group.candidates.filter(pk=body.candidate_id).exists()):
        raise HttpError(422, "请选择本组候选。")
    if not ReviewGroup.objects.filter(pk=gid, revision=group.revision).update(revision=F("revision")+1):
        conflict()
    return decision_json(Decision.objects.create(group=group, revision=group.revision+1,
        candidate_id=body.candidate_id, verdict=body.verdict, author=user, comment=body.comment))


def detail(gid):
    g = get_object_or_404(ReviewGroup, pk=gid)
    decision = g.decisions.order_by("-revision").first()
    candidates = []
    for c in g.candidates.order_by("ordinal").prefetch_related("views__version__locations"):
        views = dict.fromkeys(["full", "target", "face"])
        for v in c.views.all():
            if data_for(v.version):
                views[v.role] = f"/api/v1/media/{v.version_id}"
        candidates.append(dict(id=str(c.id), ordinal=c.ordinal, label=c.key, views=views,
                               seed=str(c.seed) if c.seed is not None else None))
    return dict(id=str(g.id), title="S"+g.key, mode=g.mode, revision=g.revision,
                candidates=candidates, decision=decision_json(decision) if decision else None)

