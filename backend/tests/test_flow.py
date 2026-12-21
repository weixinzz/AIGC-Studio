from uuid import uuid4
import pytest
from studio.models import ReviewGroup, Decision
from studio.media import resolve

BASE = "/api/v1/"
pytestmark = pytest.mark.django_db


def post(client, path, body, status=200):
    r = client.post(BASE+path, body, content_type="application/json")
    assert r.status_code == status, r.content[:250]
    return r.json()


def test_session(client, reviewer):
    assert client.get(BASE+"review-groups").status_code == 401
    reviewer.handler.enforce_csrf_checks = True
    assert reviewer.post(BASE+"actions/confirm", {}, content_type="application/json").status_code == 403


def test_review(reviewer):
    path = "review-groups/" + str(ReviewGroup.objects.get(key="04").id)
    group = reviewer.get(BASE+path).json()
    c = group["candidates"][2]
    assert c["label"] == "C" and c["views"]["face"] is None
    assert reviewer.get(c["views"]["full"]).status_code == 200
    body = dict(request_id=str(uuid4()), expected_revision=1, verdict="pick", candidate_id=c["id"])
    result = post(reviewer, path+"/decisions", body)
    assert post(reviewer, path+"/decisions", body) == result
    assert reviewer.get(BASE+path).json()["decision"] == result
    post(reviewer, path+"/decisions", dict(body, comment="changed"),409)
    post(reviewer, path+"/decisions", dict(body, request_id=str(uuid4())),409)
    assert Decision.objects.count() == 1
    foreign = ReviewGroup.objects.get(key="08").candidates.first()
    post(reviewer, path+"/decisions", dict(body, request_id=str(uuid4()), expected_revision=2,
                                          candidate_id=str(foreign.id)),422)


@pytest.mark.parametrize("rel",["../secret", "C:/test", "/absolute", r"..\evil"])
def test_path(rel):
    with pytest.raises(ValueError):
        resolve("replay", rel)


def test_replay(reviewer):
    from django.core.management import call_command
    from studio.models import Quota, Task, Attempt
    gid = str(ReviewGroup.objects.get(key="04").id)
    ctx = reviewer.get(BASE+"review-groups/"+gid+"/history").json()
    body = dict(request_id=str(uuid4()), group_id=gid, expected_revision=1,
                source_task_id=ctx["history"][0]["id"], count=2)
    preview = post(reviewer, "actions/preview", body)
    assert preview["slots"] == [2000,3000]
    assert Quota.objects.get().reserved == 0
    confirm = dict(request_id=str(uuid4()), expected_revision=1,
                   preview_id=preview["preview_id"], digest=preview["digest"])
    post(reviewer,"actions/confirm",dict(confirm,digest="bad"),409)
    result = post(reviewer, "actions/confirm", confirm,202)
    assert result == post(reviewer,"actions/confirm",confirm,202)
    post(reviewer, "actions/confirm", dict(confirm,request_id=str(uuid4())),409)
    assert Quota.objects.get().reserved == 2
    post(reviewer, "queue", dict(request_id=str(uuid4()),expected_revision=1,paused=True))
    call_command("replay_worker", once=True)
    assert not Attempt.objects.exists()
    post(reviewer, "queue", dict(request_id=str(uuid4()),expected_revision=2,paused=False))
    for _ in range(3):
        call_command("replay_worker", once=True)
    run = reviewer.get(BASE+"runs/"+result["run_id"]).json()
    assert run["state"] == "succeeded"
    assert [t["seed"] for t in run["tasks"]] == ["12004","13004"]
    assert Attempt.objects.count() == 2 and Quota.objects.get().used == 5
    assert Task.objects.count() == 5
    assert post(reviewer,"actions/preview",dict(body,request_id=str(uuid4())))["blocked_reasons"]


def test_recovery(reviewer, monkeypatch):
    from datetime import timedelta
    from django.utils import timezone
    from studio.models import Attempt, Task, Quota
    from studio.management.commands.replay_worker import claim, heartbeat, finish, recover
    import socket
    gid = str(ReviewGroup.objects.get(key="04").id)
    ctx = reviewer.get(BASE+"review-groups/"+gid+"/history").json()
    body = dict(request_id=str(uuid4()), group_id=gid, expected_revision=1,
                source_task_id=ctx["history"][0]["id"], count=1)
    preview = post(reviewer, "actions/preview", body)
    post(reviewer, "actions/confirm",dict(request_id=str(uuid4()),expected_revision=1,
         preview_id=preview["preview_id"],digest=preview["digest"]),202)
    monkeypatch.setattr(socket.socket, "connect", lambda *args: pytest.fail("external connection"))
    old = claim()
    assert heartbeat(old.id, old.lease_token)
    assert not heartbeat(old.id, uuid4())
    past = timezone.now() - timedelta(minutes=2)
    Task.objects.filter(pk=old.id).update(lease_until=past)
    assert not heartbeat(old.id,old.lease_token)
    assert not finish(old.id,old.lease_token)
    assert recover()["recovered"] == 1
    next_task = claim()
    assert old.id == next_task.id and old.seed == next_task.seed
    assert not finish(old.id,old.lease_token)
    Task.objects.filter(pk=old.id).update(lease_until=past,state="running")
    assert recover()["unknown"] == 1
    assert claim() is None
    assert Attempt.objects.get(task=old,seq=2).state == "unknown"
    assert Quota.objects.get().reserved == 1
    old.run.refresh_from_db()
    assert old.run.state == "unknown"


def test_stale_plan_and_orphan(reviewer):
    group = ReviewGroup.objects.get(key="04")
    gid = str(group.pk)
    orphan = str(ReviewGroup.objects.get(key="08").pk)
    assert reviewer.get(BASE+"review-groups/"+orphan+"/history").json()["remaining"] == 0
    body = dict(request_id=str(uuid4()), group_id=gid, expected_revision=1,
                source_task_id=str(group.candidates.first().task_id),count=1)
    result = post(reviewer,"actions/preview",body)
    post(reviewer,"review-groups/"+gid+"/decisions",
         dict(request_id=str(uuid4()),expected_revision=1,verdict="approved"))
    post(reviewer,"actions/confirm",dict(request_id=str(uuid4()),expected_revision=1,
         preview_id=result["preview_id"],digest=result["digest"]),409)


def test_missing_and_changed_file(reviewer):
    c = ReviewGroup.objects.get(key="04").candidates.get(ordinal=0)
    v = c.views.get(role="full").version
    loc = v.locations.get()
    path = resolve(loc.root,loc.rel)
    path.write_bytes(b"unexpected data")
    assert reviewer.get(BASE+"media/"+str(v.pk)).status_code==404
    path.unlink()
    detail = reviewer.get(BASE+"review-groups/"+str(c.group_id)).json()
    assert detail["candidates"][0]["views"]["full"] is None
    assert reviewer.get(BASE+"media/"+str(v.pk)).status_code==404


def test_decision_history(reviewer):
    g = ReviewGroup.objects.get(key="04")
    path = "review-groups/"+str(g.id)+"/decisions"
    for rev, verdict in enumerate(["approved","reject","pending"],1):
        post(reviewer,path,dict(request_id=str(uuid4()),expected_revision=rev,verdict=verdict))
    assert list(g.decisions.order_by("revision").values_list("verdict",flat=True))==["approved","reject","pending"]
    post(reviewer,path,dict(request_id=str(uuid4()),expected_revision=4,verdict="approved",
                            candidate_id=str(g.candidates.first().pk)),422)

