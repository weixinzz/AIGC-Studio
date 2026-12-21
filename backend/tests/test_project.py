from uuid import uuid4
import pytest

pytestmark = pytest.mark.django_db
base = "/api/v1/"


def test_project(reviewer):
    def write(path, expected=200, method="post", **kwargs):
        res = getattr(reviewer,method)(base+path, dict(request_id=str(uuid4()),**kwargs),content_type="application/json")
        assert res.status_code==expected,res.content[:200]
        return res.json()
    project = write("projects",201,name="试样")
    write("projects",422,name=" 试样 ")
    path = "projects/"+project["id"]
    write(path+"/rules",422,"put",first=3,cap=2,expected_revision=1)
    write(path+"/bindings",422,"put",version_ids=[str(uuid4())],expected_revision=1)
    asset = reviewer.get(base+"assets").json()["items"][0]
    write(path+"/bindings",200,"put",version_ids=[asset["id"]],expected_revision=1)
    p = write(path+"/rules",200,"put",first=2,cap=4,expected_revision=2)
    s = p["shots"][0]
    review = "shots/"+s["id"]+"/reviews"
    def judge(rev,verdict):
        return write(review,200,expected_revision=rev,comment="test",**{"status":verdict})
    def preview(rev):
        return write("plans/preview",project_id=p["id"],expected_revision=rev)
    assert preview(3)["count"]==0
    judge(1,"approved")
    plan = preview(4)
    assert plan["count"]==2
    judge(2,"drop")
    write("plans/"+plan["id"]+"/confirm",409,expected_revision=4,digest=plan["digest"])
    assert preview(5)["count"]==0
    judge(3,"approved")
    plan = preview(6)
    result = write("plans/"+plan["id"]+"/confirm",202,expected_revision=6,digest=plan["digest"])
    assert result["task_count"]==2
    assert preview(7)["count"]==0
    from django.core.management import call_command
    for _ in range(2):
        call_command("replay_worker",once=True)
    assert reviewer.get(base+"runs/"+result["run_id"]).json()["state"]=="succeeded"


    from studio.models import Candidate, Task
    outputs=Candidate.objects.filter(task__run_id=result["run_id"])
    assert outputs.count()==2
    group=outputs.first().group
    assert group.candidates.count()==2
    ctx=reviewer.get(base+"review-groups/"+str(group.id)+"/history").json()
    assert ctx["remaining"]==2
    extra=write("actions/preview",group_id=str(group.id),source_task_id=ctx["history"][0]["id"],
                count=1,expected_revision=1)
    assert extra["slots"]==[2000]
    rerun=write("actions/confirm",202,preview_id=extra["preview_id"],digest=extra["digest"],expected_revision=1)
    call_command("replay_worker",once=True)
    assert Task.objects.get(run_id=rerun["run_id"]).state=="succeeded"
    assert reviewer.get(base+"review-groups/"+str(group.id)+"/history").json()["remaining"]==1


    details = reviewer.get(base+path).json()
    assert details["group_count"] == details["run_count"] == 2
    assert details["plan_count"] > 0 and details["rule_version"] > 1
    other = write("projects",201,name="独立项目")
    for route in ["runs","review-groups"]:
        url = base+route+"?project_id="
        assert len(reviewer.get(url+p["id"]).json()["items"]) == 2
        assert reviewer.get(url+other["id"]).json()["items"] == []

