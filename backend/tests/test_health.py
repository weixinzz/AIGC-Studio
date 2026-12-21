import pytest
from django.test import Client

HEALTH_URL = "/api/v1/health"
LOOPBACK_HOSTS = ("localhost", "127.0.0.1")
EXPECTED_PAYLOAD = {"status": "ok", "mode": "replay"}


@pytest.mark.parametrize("host", LOOPBACK_HOSTS)
def test_health_get_returns_exact_replay_payload(host):
    response = Client(SERVER_NAME=host).get(HEALTH_URL)

    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("application/json")
    payload = response.json()
    assert payload == EXPECTED_PAYLOAD
    assert set(payload) == {"status", "mode"}


@pytest.mark.parametrize("host", LOOPBACK_HOSTS)
def test_health_post_is_method_not_allowed(host):
    response = Client(SERVER_NAME=host).post(
        HEALTH_URL, data=b"{}", content_type="application/json"
    )

    assert response.status_code == 405
    assert b"replay" not in response.content


def test_replay_service_stays_local_and_schema_free():
    from config import settings

    from config.api import api

    assert settings.DEBUG is False
    assert settings.ALLOWED_HOSTS == list(LOOPBACK_HOSTS)
    assert settings.DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
    assert settings.DATABASES["default"]["TEST"]["NAME"] == ":memory:"
    assert api.openapi_url is None
    assert api.docs_url is None


def test_reject_external_host(client):
    assert client.get(HEALTH_URL, HTTP_HOST="studio.example").status_code == 400


@pytest.mark.parametrize("path", ["/api/v1/docs", "/api/v1/openapi.json", "/admin/"])
def test_private_routes_unavailable(client, path):
    assert client.get(path, HTTP_HOST="localhost").status_code == 404
