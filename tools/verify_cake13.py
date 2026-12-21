"""Reproducible local check for the 2026-12-21 acceptance snapshot, no network."""
import json
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
import django
django.setup()
from django.conf import settings
from studio.offline.assets import check_assets
from studio.offline.service import source,compile_plan,audit

KEY="860d759bc50cd45842209c5f8f6ef8d809fad0208064f57b7d11541254fcf99f"


def check():
    data=source(KEY)
    report=audit(data)
    assert set(report["conflicts"])=={"61","69","85","86","89","90","94","98"}
    assert len(data["shots"])==41 and len(data["characters"])==8
    assert len(data["batches"])==27 and len(data["assets"])==56
    assert not check_assets(data,{k:v["sha256"] for k,v in data["assets"].items()},settings.OFFLINE_ASSET_ROOTS)
    assert {key:report["counts"][key] for key in ("success","failed","compared","exact")}=={
        "success":484,"failed":14,"compared":483,"exact":248}
    assert data["batches"]["CAKE13-07"]["counts"]["exact"]==42
    assert data["batches"]["CAKE13-03r1"]["counts"]["exact"]==6
    assert [(r["code"],r["slot"]) for r in data["batches"]["CAKE13-03"]["records"]
            if r["differences"]]==[("87",0),("87",1000)]
    v=SimpleNamespace(book=SimpleNamespace(source_digest=KEY),book_id=UUID(int=1),revision=1,
        config=dict(char="03",series="fresh",first=2,cap=4,strength=0.8,changes={},workflow={},prefix="",suffix=""))
    for char,role in data["characters"].items():
        v.config["char"]=char
        plan=compile_plan(v,data)
        assert not plan["errors"] and len(plan["tasks"])==42
        assert plan==compile_plan(v,data)
        assert len(set(t["seed"] for t in plan["tasks"]))==42
        assert Counter(t["arm"] for t in plan["tasks"])=={"A":6,"CN":36}
        for t in plan["tasks"]:
            assert t["code"] not in report["conflicts"]
            assert t["graph"]["20"]["inputs"]["image"]==role["face"]
            assert t["seed"]==role["seed"]+int(t["code"])+t["slot"]
            assert t["graph"]["7"]["inputs"]["noise_seed"]==t["seed"]
            if t["code"]=="97":
                assert t["graph"]["22"]["inputs"]["image"]=="skel13_63.png"
    v.config.update(char="03",series="03")
    plan=compile_plan(v,data)
    assert len(plan["tasks"])==36 and not plan["errors"]
    assert all(t["slot"] in (2000,3000) and t["code"] not in ("80","82","87") for t in plan["tasks"])
    print("PASS 8 roles x 42 dry tasks, 36 extensions, 56 inputs, 27 historical batches")
    print(json.dumps(report["counts"],sort_keys=True))


if __name__=="__main__":
    check()

