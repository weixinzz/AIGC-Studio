import pytest
from django.core.management import call_command
from django.test import Client


@pytest.fixture(autouse=True)
def isolate_files(settings, tmp_path):
    settings.REPLAY_ROOT = tmp_path / "media"


@pytest.fixture
def reviewer(db, django_user_model):
    call_command("import_replay")
    user = django_user_model.objects.create_user("reviewer")
    client = Client()
    client.force_login(user)
    return client

