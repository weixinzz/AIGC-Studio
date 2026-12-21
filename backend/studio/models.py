import uuid

from django.conf import settings
from django.db import models


class Record(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class SourceRef(Record):
    class LinkState(models.TextChoices):
        MATCHED = "matched", "Matched"
        UNMATCHED = "unmatched", "Unmatched"

    namespace = models.CharField(max_length=255)
    kind = models.CharField(max_length=64)
    legacy_key = models.CharField(max_length=255)
    digest = models.CharField(max_length=255, blank=True)
    target_id = models.CharField(max_length=255, null=True, blank=True)
    link_state = models.CharField(
        max_length=16, choices=LinkState.choices, default=LinkState.UNMATCHED
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["namespace", "kind", "legacy_key"],
                name="uniq_sourceref_namespace_kind_legacy",
            )
        ]

    def __str__(self):
        return f"{self.namespace}:{self.kind}:{self.legacy_key}"


class Asset(Record):
    kind = models.CharField(max_length=64)
    name = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.kind}/{self.name}"


class AssetVersion(Record):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="versions")
    revision = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "revision"], name="uniq_assetversion_asset_revision"
            )
        ]

    def __str__(self):
        return f"{self.asset_id}#{self.revision}"


class Location(Record):
    root = models.CharField(max_length=64)
    rel = models.CharField(max_length=1024)
    version = models.ForeignKey(
        AssetVersion, on_delete=models.PROTECT, related_name="locations"
    )
    fingerprint = models.CharField(max_length=255, blank=True)
    available = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["root", "rel"], name="uniq_location_root_rel")
        ]

    def __str__(self):
        return f"{self.root}/{self.rel}"


class ReviewBatch(Record):
    legacy_key = models.CharField(max_length=255)
    title = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.legacy_key


class ReviewGroup(Record):
    batch = models.ForeignKey(
        ReviewBatch, on_delete=models.PROTECT, related_name="groups"
    )
    key = models.CharField(max_length=255)
    mode = models.CharField(max_length=64)
    sort = models.IntegerField(default=0)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["batch", "key"], name="uniq_reviewgroup_batch_key")
        ]

    def __str__(self):
        return f"{self.batch_id}/{self.key}"


class Candidate(Record):
    task = models.ForeignKey('Task', models.PROTECT, null=True)
    group = models.ForeignKey(
        ReviewGroup, on_delete=models.PROTECT, related_name="candidates"
    )
    key = models.CharField(max_length=255)
    ordinal = models.PositiveIntegerField()
    seed = models.BigIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["group", "key"], name="uniq_candidate_group_key"
            ),
            models.UniqueConstraint(
                fields=["group", "ordinal"], name="uniq_candidate_group_ordinal"
            ),
        ]

    @property
    def label(self):
        return self.key

    def __str__(self):
        return self.label


class CandidateView(Record):
    class Role(models.TextChoices):
        FULL = "full", "Full"
        TARGET = "target", "Target"
        FACE = "face", "Face"

    candidate = models.ForeignKey(
        Candidate, on_delete=models.PROTECT, related_name="views"
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    version = models.ForeignKey(
        AssetVersion, on_delete=models.PROTECT, null=True, blank=True
    )
    crop = models.JSONField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["candidate", "role"], name="uniq_candidaterview_candidate_role"
            )
        ]

    def __str__(self):
        return f"{self.candidate_id}:{self.role}"


class Decision(Record):
    class Verdict(models.TextChoices):
        APPROVED = "approved", "Approved"
        PENDING = "pending", "Pending"
        PICK = "pick", "Pick"
        REJECT = "reject", "Reject"

    group = models.ForeignKey(
        ReviewGroup, on_delete=models.PROTECT, related_name="decisions"
    )
    revision = models.PositiveIntegerField()
    verdict = models.CharField(max_length=16, choices=Verdict.choices)
    candidate = models.ForeignKey(
        Candidate, on_delete=models.PROTECT, null=True, blank=True, related_name="decisions"
    )
    comment = models.TextField(blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="decisions"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["group", "revision"], name="uniq_decision_group_revision"
            )
        ]

    def __str__(self):
        return f"{self.group_id}@{self.revision}:{self.verdict}"


class Request(Record):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requests"
    )
    operation = models.CharField(max_length=255)
    request_id = models.CharField(max_length=255)
    body_hash = models.CharField(max_length=64, blank=True)
    response = models.JSONField(null=True, blank=True)
    status = models.PositiveIntegerField(default=200)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["actor", "operation", "request_id"],
                name="uniq_request_actor_operation_request_id",
            )
        ]

    def __str__(self):
        return f"{self.operation}:{self.request_id}"


class Project(Record):
    revision = models.PositiveIntegerField(default=1)
    name = models.CharField(max_length=80)
    normalized_name = models.CharField(max_length=80, unique=True)
    budget = models.DecimalField(max_digits=14, decimal_places=6, null=True)
    state = models.CharField(max_length=20, default="replay")


class Deck(Record):
    project = models.ForeignKey(Project, models.PROTECT)
    key = models.CharField(max_length=80)

    class Meta:
        unique_together = ("project", "key")


class Shot(Record):
    deck = models.ForeignKey(Deck, models.PROTECT)
    code = models.CharField(max_length=40)
    mode = models.CharField(max_length=20, default="ab")
    enabled = models.BooleanField(default=True)
    anchor = models.CharField(max_length=128)
    revision = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("deck", "code")


class Cast(Record):
    project = models.ForeignKey(Project, models.PROTECT)
    code = models.CharField(max_length=40)
    character_version = models.ForeignKey(AssetVersion, models.PROTECT)

    class Meta:
        unique_together = ("project", "code")


class Quota(Record):
    project = models.ForeignKey(Project, models.PROTECT)
    deck = models.ForeignKey(Deck, models.PROTECT)
    shot = models.ForeignKey(Shot, models.PROTECT)
    cast = models.ForeignKey(Cast, models.PROTECT)
    series = models.CharField(max_length=64)
    used = models.PositiveIntegerField(default=0)
    reserved = models.PositiveIntegerField(default=0)
    limit = models.PositiveIntegerField()

    class Meta:
        unique_together = ("project","deck","shot","cast","series")
        constraints = [models.CheckConstraint(condition=models.Q(limit__gte=models.F("used")+models.F("reserved")),
                                              name="quota_total")]


class Binding(Record):
    project = models.ForeignKey(Project, models.PROTECT, related_name="bindings")
    scope_key = models.CharField(max_length=64)
    role = models.CharField(max_length=24)
    ordinal = models.PositiveIntegerField()
    asset_version = models.ForeignKey(AssetVersion, models.PROTECT)

    class Meta:
        unique_together = ("project","scope_key","role","ordinal")


class PresetVersion(Record):
    kind = models.CharField(max_length=20)
    key = models.CharField(max_length=64)
    revision = models.PositiveIntegerField()
    body = models.JSONField()

    class Meta:
        unique_together = ("kind","key","revision")


class Assignment(Record):
    project = models.ForeignKey(Project, models.PROTECT, related_name="assignments")
    scope_key = models.CharField(max_length=64)
    slot = models.CharField(max_length=32)
    preset_version = models.ForeignKey(PresetVersion, models.PROTECT)

    class Meta:
        unique_together = ("project","scope_key","slot")


class ShotReview(Record):
    shot = models.ForeignKey(Shot, models.PROTECT, related_name="reviews")
    revision = models.PositiveIntegerField()
    status = models.CharField(max_length=16)
    rating = models.PositiveIntegerField(null=True)
    comment = models.TextField(blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)

    class Meta:
        unique_together = ("shot","revision")


class PlanRevision(Record):
    deck = models.ForeignKey(Deck, models.PROTECT, related_name="plans")
    revision = models.PositiveIntegerField()
    manifest = models.JSONField()
    digest = models.CharField(max_length=64)
    approved_digest = models.CharField(max_length=64, blank=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)

    class Meta:
        unique_together = ("deck","revision")


class Run(Record):
    plan = models.OneToOneField(PlanRevision, models.PROTECT, null=True)
    kind = models.CharField(max_length=20)
    parent = models.ForeignKey("self", models.PROTECT, null=True)
    state = models.CharField(max_length=20)
    source_ref = models.ForeignKey(SourceRef, models.PROTECT, null=True)


class Task(Record):
    run = models.ForeignKey(Run, models.PROTECT, related_name="tasks")
    quota = models.ForeignKey(Quota, models.PROTECT, related_name="tasks")
    shot = models.ForeignKey(Shot, models.PROTECT)
    cast = models.ForeignKey(Cast, models.PROTECT)
    arm = models.CharField(max_length=30)
    slot = models.PositiveIntegerField()
    op = models.CharField(max_length=20, default="replay")
    seed = models.BigIntegerField()
    spec = models.JSONField()
    parent = models.ForeignKey("self", models.PROTECT, null=True)
    state = models.CharField(max_length=20)
    lease_token = models.UUIDField(null=True)
    lease_until = models.DateTimeField(null=True)

    class Meta:
        unique_together = ("run","shot","cast","arm","slot","op")
        indexes = [models.Index(fields=["state","lease_until"])]


class Attempt(Record):
    task = models.ForeignKey(Task, models.PROTECT, related_name="attempts")
    seq = models.PositiveIntegerField()
    state = models.CharField(max_length=20)
    remote_id = models.CharField(max_length=80, blank=True)
    error = models.CharField(max_length=80, blank=True)

    class Meta:
        unique_together = ("task","seq")


class Preview(Record):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    group = models.ForeignKey(ReviewGroup, models.PROTECT)
    source = models.ForeignKey(Task, models.PROTECT)
    count = models.PositiveIntegerField()
    digest = models.CharField(max_length=64)
    run = models.OneToOneField(Run, models.PROTECT, null=True)


class Intake(Record):
    name = models.CharField(max_length=16, unique=True, default="replay")
    paused = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)




class OfflineBook(Record):
    name = models.CharField(max_length=96)
    source_digest = models.CharField(max_length=64, db_index=True)
    revision = models.PositiveIntegerField(default=1)
    parent_version = models.ForeignKey("OfflineVersion",models.PROTECT,null=True,related_name="copies")
    normalized_name = models.CharField(max_length=128,unique=True,null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source_digest"],
                       condition=models.Q(parent_version__isnull=True),name="one_origin_per_snapshot")]


class OfflineVersion(Record):
    book = models.ForeignKey(OfflineBook,models.PROTECT,related_name="versions")
    revision = models.PositiveIntegerField()
    config = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL,models.PROTECT,null=True)

    class Meta:
        unique_together = ("book","revision")


class OfflineBundle(Record):
    version = models.ForeignKey(OfflineVersion,models.PROTECT,related_name="bundles")
    digest = models.CharField(max_length=64)
    manifest = models.JSONField()
    author = models.ForeignKey(settings.AUTH_USER_MODEL,models.PROTECT)

    class Meta:
        unique_together = ("version","digest")

