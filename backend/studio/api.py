from uuid import UUID
from typing import Literal
from django.http import HttpResponse, JsonResponse, Http404
from django.shortcuts import get_object_or_404
from ninja import Router, Schema, Field
from ninja.security import django_auth
from . import services as svc
from .models import ReviewGroup, AssetVersion
from .media import data_for

router = Router(auth=django_auth)


class Write(Schema):
    request_id: UUID
    expected_revision: int = Field(ge=1, strict=True)


class Verdict(Write):
    verdict: Literal["pick","approved","reject","pending"]
    candidate_id: UUID | None = None
    comment: str = Field(default="", max_length=2000)


def page(query, cursor, serialize):
    cursor = max(0, cursor)
    rows = list(query[cursor:cursor+31])
    return dict(items=[serialize(r) for r in rows[:30]],
                next_cursor=cursor+30 if len(rows)>30 else None)


@router.get("/review-groups")
def groups(request, cursor: int=0, project_id: UUID | None=None):
    query = ReviewGroup.objects.select_related("batch")
    if project_id:
        query = query.filter(candidates__task__shot__deck__project_id=project_id).distinct()
    return page(query.order_by("sort","created_at","id"), cursor,
                lambda g: dict(id=str(g.id), title="S"+g.key if g.sort<100 else f"S{g.key} · {g.batch.title}"))


@router.get("/review-groups/{gid}")
def group_detail(request, gid: UUID):
    return svc.detail(gid)


@router.get("/media/{vid}")
def media(request, vid: UUID):
    data = data_for(get_object_or_404(AssetVersion, pk=vid))
    if not data:
        raise Http404
    return HttpResponse(data, content_type="image/svg+xml",
        headers={"Content-Security-Policy":"default-src 'none'; sandbox", "Cache-Control":"private, no-store"})


@router.post("/review-groups/{gid}/decisions")
def decisions(request, gid: UUID, body: Verdict):
    return svc.write(request.user, f"decision:{gid}", body, lambda: svc.decide(request.user, gid, body))


from . import history as replay
from .models import Run, Intake


class PreviewInput(Write):
    group_id: UUID
    source_task_id: UUID
    count: int = Field(strict=True, ge=1, le=100)


class ConfirmInput(Write):
    preview_id: UUID
    digest: str


class PauseInput(Write):
    paused: bool


@router.get("/review-groups/{gid}/history")
def history(request, gid: UUID):
    return replay.history(gid)


@router.post("/actions/preview")
def preview(request, body: PreviewInput):
    return svc.write(request.user,"preview",body,lambda: replay.preview(request.user,body))


@router.post("/actions/confirm")
def confirm(request, body: ConfirmInput):
    result = svc.write(request.user,"confirm",body,lambda: replay.confirm(request.user,body))
    return JsonResponse(result,status=202)


@router.get("/runs/{rid}")
def run(request, rid: UUID):
    return replay.serialize(get_object_or_404(Run,pk=rid))


@router.get("/runs")
def runs(request, cursor: int=0, project_id: UUID | None=None):
    node = Intake.objects.filter(name="replay").first() or Intake()
    query = Run.objects.exclude(kind="history").order_by("-created_at","id").prefetch_related("tasks__attempts")
    if project_id:
        query = query.filter(tasks__shot__deck__project_id=project_id).distinct()
    return dict(paused=node.paused,revision=node.revision,**page(query,cursor,replay.serialize))


@router.post("/queue")
def queue(request, body: PauseInput):
    return svc.write(request.user,"queue",body,lambda: replay.pause(body))


from . import projects as job


class Create(Schema):
    name: str = Field(max_length=32)
    request_id: UUID


class Bind(Write):
    version_ids: list[UUID]


class Rules(Write):
    first: int = Field(strict=True)
    cap: int = Field(strict=True)


class Review(Write):
    status: Literal["pending","approved","revise","drop"]
    comment: str = Field(default="", max_length=2000)


class Plan(Write):
    project_id: UUID


class Approval(Write):
    digest: str


@router.get("/projects")
def projects(request, cursor: int=0):
    return page(job.available(),cursor,job.describe)


@router.post("/projects")
def create(request, body: Create):
    result = svc.write(request.user,"create",body,lambda:job.create(body.name))
    return JsonResponse(result,status=201)


@router.get("/projects/{pid}")
def project(request, pid: UUID):
    return job.describe(get_object_or_404(job.available(),pk=pid))


@router.get("/assets")
def assets(request, cursor: int=0):
    return page(job.samples(),cursor,job.asset)


@router.put("/projects/{pid}/bindings")
def bindings(request, pid: UUID, body: Bind):
    return svc.write(request.user,f"bind:{pid}",body,
        lambda:job.bind(job.checked(pid,body.expected_revision),body.version_ids))


@router.put("/projects/{pid}/rules")
def rules(request, pid: UUID, body: Rules):
    def save():
        p = job.checked(pid,body.expected_revision)
        job.rules(p,body.first,body.cap)
        return job.advance(p)
    return svc.write(request.user,f"rules:{pid}",body,save)


@router.post("/shots/{sid}/reviews")
def review(request, sid: UUID, body: Review):
    return svc.write(request.user,f"review:{sid}",body,lambda:job.review(request.user,sid,body))


@router.post("/plans/preview")
def plan(request, body: Plan):
    return svc.write(request.user,"plan",body,
        lambda:job.preview(request.user,job.checked(body.project_id,body.expected_revision)))


@router.post("/plans/{pid}/confirm")
def approve(request, pid: UUID, body: Approval):
    result = svc.write(request.user,f"approve:{pid}",body,lambda:job.confirm(request.user,pid,body))
    return JsonResponse(result,status=202)

