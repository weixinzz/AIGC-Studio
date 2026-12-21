from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.static import serve
from .api import api


@login_required
@ensure_csrf_cookie
def home(request):
    return serve(request, "index.html", document_root=settings.WEB)


urlpatterns = [
    path("", home),
    path("login/", LoginView.as_view(template_name="login.html")),
    path("logout/", LogoutView.as_view()),
    path("assets/<str:path>", serve, {"document_root": settings.WEB / "assets"}),
    path("api/v1/", api.urls),
]
