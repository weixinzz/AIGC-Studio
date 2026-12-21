from typing import Literal
from uuid import UUID

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from ninja import Router,Schema,Field
from ninja.security import django_auth
from pydantic import ConfigDict

from ..models import OfflineBook,OfflineBundle
from ..services import write
from . import service as svc

router=Router(auth=django_auth)


class Strict(Schema):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)


class Patch(Strict):
    code: str
    body: str | None=Field(None,min_length=1,max_length=16000)
    extra: str | None=Field(None,max_length=4000)
    comment: str | None=Field(None,max_length=2000)
    first: int | None=Field(None,ge=1,le=8,strict=True)
    strength: float | None=Field(None,ge=0,le=2,strict=True)
    status: Literal["approved","drop","pending","revise"] | None=None
    pose: str | None=None
    inherit: bool=False


class Template(Strict):
    arm: Literal["A","CN"]
    nodes: dict


class Change(Strict):
    request_id: UUID
    expected_revision: int=Field(ge=1,strict=True)


class Edit(Change):
    char: str | None=None
    first: int | None=Field(None,ge=1,le=8,strict=True)
    cap: int | None=Field(None,ge=1,le=8,strict=True)
    strength: float | None=Field(None,ge=0,le=2,strict=True)
    series: Literal["fresh","03"] | None=None
    prefix: str | None=Field(None,max_length=2000)
    suffix: str | None=Field(None,max_length=2000)
    changes: list[Patch]=Field(default_factory=list,max_length=100)
    restore: int | None=Field(None,ge=1,strict=True)
    template: Template | None=None
    reset_templates: bool=False


class Clone(Change):
    name: str=Field(min_length=1,max_length=48)


class Freeze(Change):
    digest: str


def private(data):
    return JsonResponse(data,headers={"Cache-Control":"private, no-store"})


@router.get("")
def books(request,cursor:int=0):
    cursor=max(0,cursor)
    rows=list(OfflineBook.objects.order_by("-created_at","id")[cursor:cursor+31])
    return private({"items":[dict(id=str(r.id),name=r.name,revision=r.revision,
                    source_digest=r.source_digest) for r in rows[:30]],
                    "next_cursor":cursor+30 if len(rows)>30 else None})


@router.post("/{bid}/clone")
def clone(request,bid:UUID,body:Clone):
    result=write(request.user,f"clone:{bid}",body,lambda:svc.clone(request.user,bid,body))
    return JsonResponse(result,status=201)


@router.get("/export/{key}")
def export(request,key:UUID):
    item=get_object_or_404(OfflineBundle,pk=key)
    value=dict(item.manifest)
    if value.pop("digest",None)!=item.digest or svc.digest(value)!=item.digest:
        svc.conflict()
    response=private(item.manifest)
    response["Content-Disposition"]=f'attachment; filename="studio-{key}.json"'
    return response


@router.get("/{bid}")
def detail(request,bid:UUID):
    return private(svc.view(*svc.context(bid)))


@router.post("/{bid}/edit")
def edit(request,bid:UUID,body:Edit):
    return write(request.user,f"offline-edit:{bid}",body,lambda:svc.edit(request.user,bid,body))


@router.get("/{bid}/preview")
def preview(request,bid:UUID):
    return private(svc.compile_plan(*svc.context(bid)))


@router.post("/{bid}/freeze")
def freeze(request,bid:UUID,body:Freeze):
    return write(request.user,f"offline-freeze:{bid}",body,lambda:svc.freeze(request.user,bid,body))

