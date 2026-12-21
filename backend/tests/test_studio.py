import pytest
from django.core.management import call_command
from studio.models import Candidate, ReviewGroup, SourceRef, AssetVersion

pytestmark = pytest.mark.django_db


def test_snapshot():
    call_command("import_replay", dry_run=True)
    assert not SourceRef.objects.exists()
    call_command("import_replay")
    before = list(AssetVersion.objects.values_list("id", flat=True))
    call_command("import_replay")
    assert set(before) == set(AssetVersion.objects.values_list("id", flat=True))
    assert ReviewGroup.objects.get(key="04").candidates.count() == 3
    assert Candidate.objects.count() == 5
    assert SourceRef.objects.filter(link_state="unmatched").exists()

