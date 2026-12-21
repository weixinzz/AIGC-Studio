from typing import Literal

from ninja import NinjaAPI, Schema

api = NinjaAPI(
    title="AIGC Studio Replay API",
    version="0.1.0",
    docs_url=None,
    openapi_url=None,
)


class HealthResponse(Schema):
    status: Literal["ok"]
    mode: Literal["replay"]


@api.get("/health", response=HealthResponse)
def health(request):
    return {"status": "ok", "mode": "replay"}

from django.http import Http404
from ninja.errors import HttpError, ValidationError, AuthenticationError, AuthorizationError
from studio.api import router
api.add_router("", router)


@api.exception_handler(AuthenticationError)
@api.exception_handler(AuthorizationError)
@api.exception_handler(Http404)
@api.exception_handler(ValidationError)
@api.exception_handler(HttpError)
def problem(request, exc):
    status = getattr(exc, "status_code", 404 if isinstance(exc, Http404) else 422)
    code, message = {
        401: ("login_required", "请先登录。"), 403: ("forbidden","无权操作。"),
        404: ("not_found","记录不存在。"), 409: ("revision_conflict","内容已变化，请刷新后重试。"),
        422: ("invalid","请检查输入。")
    }.get(status, ("error","请求失败。"))
    if isinstance(exc, HttpError) and status in (409, 422):
        message = str(exc)
    return api.create_response(request, dict(code=code, message=message, fields={}),status=status)


from studio.offline.api import router as offline_router
api.add_router("/offline",offline_router)
