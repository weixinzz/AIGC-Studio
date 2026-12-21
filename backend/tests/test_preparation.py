import json
from uuid import uuid4
import pytest
from studio.models import OfflineBook, OfflineVersion, Task
from studio.offline.compiler import digest

pytestmark=pytest.mark.django_db


def test_preparation(reviewer, settings, tmp_path):
    settings.OFFLINE_ROOT=tmp_path
    settings.OFFLINE_ASSET_ROOTS={"input":tmp_path}
    (tmp_path/"a.png").write_bytes(b"fixture")
    import hashlib
    data=dict(schema_version=1, shots={},characters={},assets={},batches={},models={},
              OUTFIT={},constants={},head="header",negative="neg",tail="tail",LIQ_SHOTS=[],
              CN_STRENGTH=0.8)
    data["models"].update(UNet="unet",CLIP="clip",VAE="vae",LORA6="lora",SIGMAS="1,0",CN_SKEL="cn")
    data["characters"]["03"]=dict(face="a.png",hair="hair",asset="input/a.png",seed=20000,look="pink")
    data["assets"]["input/a.png"]=dict(kind="face",sha256=hashlib.sha256(b"fixture").hexdigest(),rel="a.png",root="input")
    for code in ("04","05"):
        data["shots"][code]=dict(code=code,title="fixture",status="approved",dropped=code=="05",
            conflict=code=="05",body="example",extra="",donor=None,skeleton=None,control=None)
    key=digest(data)
    (tmp_path/(key+".json")).write_text(json.dumps(data))
    from studio.offline.service import register
    book=register(key)
    assert register(key)==book and OfflineBook.objects.count()==1
    url=f"/api/v1/offline/{book.id}"
    def send(route,rev,status=200,**body):
        result=reviewer.post(url+route,dict(request_id=str(uuid4()),expected_revision=rev,**body),
                             content_type="application/json")
        assert result.status_code==status, result.content[:150]
        return result.json()
    assert reviewer.get(url).json()["revision"]==1
    send("/edit",1,422,changes=[dict(code="05",status="approved")])
    send("/edit",1,422,changes=[dict(code="04",body="changed"),dict(code="99",status="drop")])
    assert OfflineVersion.objects.count()==1
    send("/edit",1,changes=[dict(code="04",body="changed")])
    send("/edit",1,409,changes=[dict(code="04",status="approved")])
    assert reviewer.get(url+"/preview").json()["tasks"]==[]
    send("/edit",2,changes=[dict(code="04",status="approved")])
    plan=reviewer.get(url+"/preview").json()
    assert [task["seed"] for task in plan["tasks"]]==[20004,21004]
    send("/freeze",3,409,digest="incorrect")
    (tmp_path/"a.png").write_bytes(b"replaced")
    send("/freeze",3,409,digest=plan["digest"])
    (tmp_path/"a.png").write_bytes(b"fixture")
    result=send("/freeze",3,digest=plan["digest"])
    stored=reviewer.get(result["url"]).json()
    assert stored["tasks"][0]["graph"]["5"]["inputs"]["prompt"]=="headerchangedtail"
    assert not Task.objects.filter(op="offline").exists()
    send("/edit",3,first=1)
    assert reviewer.get(result["url"]).json()==stored


    clone_request=dict(request_id=str(uuid4()),expected_revision=4,name="副本")
    clone=reviewer.post(url+"/clone",clone_request,content_type="application/json")
    assert clone.status_code==201
    assert reviewer.post(url+"/clone",clone_request,content_type="application/json").json()==clone.json()
    send("/clone",4,422,name="副本")
    child=reviewer.get("/api/v1/offline/"+clone.json()["id"]).json()
    assert child["revision"]==1 and child["rules"]["first"]==1 and child["bundles"]==[]
    assert register(key)==book
    assert len(reviewer.get("/api/v1/offline").json()["items"])==2
    assert reviewer.get(url).json()["revision"]==4


    bad=reviewer.post(url+"/edit",dict(request_id=str(uuid4()),expected_revision=4,
        unknown_field="not allowed"),content_type="application/json")
    assert bad.status_code==422
    from django.test import Client
    assert Client().get(result["url"]).status_code==401
    protected=Client(enforce_csrf_checks=True)
    protected.cookies=reviewer.cookies
    assert protected.post(url+"/edit",dict(request_id=str(uuid4()),expected_revision=4,first=2),
                          content_type="application/json").status_code==403
    (tmp_path/(key+".json")).write_text("{}")
    assert reviewer.get(url+"/preview").status_code==422
    assert reviewer.get(result["url"]).json()==stored


@pytest.mark.parametrize("unsafe",["../photo.png","D:/outside.png","/root.png","file.png:suffix","invalid.txt"])
def test_input_boundary(unsafe,tmp_path):
    from studio.offline.assets import checked_path
    with pytest.raises(ValueError):
        checked_path({"input":tmp_path},"input",unsafe)

