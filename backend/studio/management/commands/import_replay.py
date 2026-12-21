import json
from hashlib import sha256
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from studio.models import (Asset, AssetVersion, Location, SourceRef, ReviewGroup,
                           ReviewBatch, Candidate, CandidateView)
from studio.media import resolve


class Command(BaseCommand):
    help = "仅导入 Studio 内置合成快照"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, dry_run=False, **options):
        rows = json.loads((Path(__file__).parents[2] / "fixture.json").read_text("utf-8"))
        changes = []
        for i, row in enumerate(rows):
            key = row["key"]
            if (not key.isdecimal() or len(set(row["arms"])) != len(row["arms"])
                    or len(row["slots"]) != len(row["arms"])):
                raise CommandError(f"第 {i+1} 行异常")
            digest = sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
            lookup = dict(namespace="replay", kind="group", legacy_key=key)
            ref = SourceRef.objects.filter(**lookup).first()
            if ref and ref.digest != digest:
                raise CommandError(f"第 {i+1} 行摘要冲突，保留旧版本")
            if not ref:
                changes.append((row, lookup, digest))
        self.stdout.write(f"新增 {len(changes)} 变更 0 缺失 {sum(len(r['missing']) for r in rows)} "
                          f"未关联 {sum(bool(r.get('orphan')) for r in rows)} 冲突 0")
        if dry_run:
            return
        batch, _ = ReviewBatch.objects.get_or_create(legacy_key="replay-01", defaults={"title":"回放样本"})
        for row, lookup, digest in changes:
            key = row["key"]
            group = ReviewGroup.objects.create(batch=batch, key=key, sort=int(key), mode="ab")
            SourceRef.objects.create(**lookup, digest=digest, target_id=group.id,
                                     link_state="unmatched" if row.get("orphan") else "matched")
            for ordinal, arm in enumerate(row["arms"]):
                seed = 10000 + int(key) + row["slots"][ordinal]
                candidate = Candidate.objects.create(group=group, key=arm, ordinal=ordinal, seed=str(seed))
                for role in ("full", "target", "face"):
                    version = None
                    if f"{arm}.{role}" not in row["missing"]:
                        version = self.make_version(key, arm, ordinal, role)
                    CandidateView.objects.create(candidate=candidate, role=role, version=version)

        from studio.history import seed_history
        for row in rows:
            seed_history(batch.groups.get(key=row['key']), row)

    def make_version(self, key, arm, ordinal, role):
        # Fixed, trusted geometry only. Never embed user-provided media or markup.
        color = ["#377168", "#ab653b", "#525e8b"][ordinal]
        box = {"full":"0 0 360 400", "target":"0 110 360 160", "face":"65 40 230 110"}[role]
        x = 145 + ordinal * 35
        data = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">
        <rect width="360" height="400" fill="#edf1ed"/>
        <circle cx="{x}" cy="107" r="62" fill="#ffdaaa"/>
        <path d="M0 360 Q{x} 20 360 360Z" fill="{color}"/>
        <circle cx="{x-18}" cy="100" r="5"/><circle cx="{x+18}" cy="100" r="5"/>
        <path d="M{x-12} 123 q12 10 24 0" stroke="#342d29" fill="none"/>
        <text x="16" y="385" font-family="sans-serif">REPLAY / {ordinal+1}</text></svg>""".encode()
        digest = sha256(data).hexdigest()
        rel = f"{key}/{arm}-{role}-{digest}.svg"
        path = resolve("replay", rel)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        asset = Asset.objects.create(kind="image", name=f"{key}-{arm}-{role}")
        version = AssetVersion.objects.create(asset=asset, revision=1, sha256=digest,
                                               metadata={"schema_version":1})
        Location.objects.create(root="replay", rel=rel, version=version, fingerprint=digest, available=True)
        return version


