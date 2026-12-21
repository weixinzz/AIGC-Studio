from copy import deepcopy
import pytest
from studio.offline.compiler import graph, slots, expand


def test_slots():
    assert slots([0,1000],2,4)==[2000,3000]
    assert slots([0,0,2000],1,4)==[3000]
    with pytest.raises(ValueError):
        slots([0,0,1000],2,4)


def test_expand():
    assert expand("{ABC}",{"ABC":"{DEF}","DEF":"ok"})=="ok"
    for d in ({},{"ABC":"{ABC}"}):
        with pytest.raises(ValueError):
            expand("{ABC}",d)


def test_graph():
    models=dict(UNet="model",VAE="vae",CLIP="clip",LORA6="lora",SIGMAS="1,0",CN_SKEL="cn")
    saved=deepcopy(models)
    a=graph(models,"face.png","test","",123,"sample",None,0.8)
    b=graph(models,"face.png","test","",123,"sample","pose.png",0.8)
    assert "110" not in a and b["110"]["inputs"]["strength"]==0.8
    assert a["7"]["inputs"]["noise_seed"]==123 and models==saved
    assert a["5"]["inputs"]["resolution"]==0



def test_strict_template():
    from studio.offline.api import Template
    from studio.offline.service import validate_template
    from ninja.errors import HttpError
    data={"models":dict(UNet="a",VAE="v",CLIP="c",LORA6="l",SIGMAS="1,0",CN_SKEL="cn")}
    nodes=graph(data["models"],"x","test","",25,"old",None,0.8)
    nodes["6"]["inputs"]["cfg"]=2
    t=Template(arm="A",nodes=deepcopy(nodes))
    validate_template(data,t)
    assert t.nodes["6"]["inputs"]["cfg"]==2
    assert t.nodes["5"]["inputs"]["prompt"]=="text"
    for key,field,value in [("1","unet_name","../x"),("6","cfg",False),("6","model",["1",0]),
                            ("6","cfg",100),("5","resolution",100)]:
        patch=deepcopy(nodes)
        patch[key]["inputs"][field]=value
        with pytest.raises(HttpError):
            validate_template(data,Template(arm="A",nodes=patch))


def test_history_counts_distinct_arms_not_attempts():
    from studio.offline.service import history
    rows=[{"code":"04","success":True,"slot":0,"arm":arm,"graph_hash":"ok"} for arm in ("A","A","CN")]
    rows.append({"code":"04","success":False,"slot":1000,"arm":"A"})
    data={"batches":{"CAKE13-03":{"records":rows},"CAKE13-03r1":{"records":[]}}}
    assert history(data,{"char":"03","series":"03"},"04")==[0,0]

