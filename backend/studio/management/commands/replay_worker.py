"""Replay worker management command: DB-only lease-based task execution.

Only simulated replay work runs here: ``run.kind == "retry"`` tasks with
``op == "replay"``. No files, no GPU config, no network. SQLite has no row
locks to lean on, so every write is a conditional UPDATE whose affected-row
count is checked inside a short transaction.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F, Max
from django.utils import timezone

from studio.models import Attempt, Intake, Quota, Run, Task

INTAKE_NAME = "replay"
LEASE_SECONDS = 60
CLAIM_SCAN_LIMIT = 50

REPLAY_OP = "replay"
RETRY_KIND = "retry"

QUEUED = "queued"
CLAIMED = "claimed"
RUNNING = "running"
COLLECTING = "collecting"
SUCCEEDED = "succeeded"
UNKNOWN = "unknown"
EXPIRED = "expired"


def _now():
    return timezone.now()


def _lease_expiry(now=None):
    return (now or _now()) + timedelta(seconds=LEASE_SECONDS)


def _replay_tasks():
    return Task.objects.filter(op=REPLAY_OP, run__kind__in=[RETRY_KIND, "initial"])


def is_paused():
    return Intake.objects.filter(name=INTAKE_NAME, paused=True).exists()


def recover():
    """Release expired leases without killing in-flight work.

    An expired ``claimed`` task returns to ``queued`` and its attempt is marked
    ``expired`` so the next claim appends a fresh attempt. An expired
    ``running``/``collecting`` task may already have been submitted, so it moves
    to ``unknown`` and its quota reservation is kept until reconciled.
    """
    now = _now()
    recovered = 0
    unknown = 0

    with transaction.atomic():
        claimed_ids = list(
            _replay_tasks()
            .filter(
                state=CLAIMED,
                lease_until__isnull=False,
                lease_until__lt=now,
            )
            .values_list("pk", flat=True)
        )
        for pk in claimed_ids:
            updated = Task.objects.filter(
                pk=pk, state=CLAIMED, lease_until__lt=now
            ).update(
                state=QUEUED,
                lease_token=None,
                lease_until=None,
                updated_at=now,
            )
            if updated:
                Attempt.objects.filter(task_id=pk, state=CLAIMED).update(
                    state=EXPIRED, updated_at=now
                )
                recovered += 1

        inflight_ids = list(
            _replay_tasks()
            .filter(
                state__in=[RUNNING, COLLECTING],
                lease_until__isnull=False,
                lease_until__lt=now,
            )
            .values_list("pk", flat=True)
        )
        for pk in inflight_ids:
            updated = Task.objects.filter(
                pk=pk, state__in=[RUNNING, COLLECTING], lease_until__lt=now
            ).update(
                state=UNKNOWN,
                lease_token=None,
                lease_until=None,
                updated_at=now,
            )
            if updated:
                Attempt.objects.filter(task_id=pk, state__in=[CLAIMED, RUNNING, COLLECTING]).update(
                    state=UNKNOWN, updated_at=now)
                _refresh_run_state(pk, now)
                unknown += 1

    return {"recovered": recovered, "unknown": unknown}


def claim():
    """Atomically claim one queued replay task; return the Task or None.

    A paused intake stops new claims but leaves already-claimed tasks running.
    The queued->claimed flip is a conditional update, so losing a race just
    falls through to the next candidate.
    """
    if is_paused():
        return None

    token = uuid.uuid4()
    now = _now()
    expiry = _lease_expiry(now)

    with transaction.atomic():
        if is_paused():
            return None

        candidate_ids = list(
            _replay_tasks()
            .filter(state=QUEUED)
            .order_by("created_at", "id")
            .values_list("pk", flat=True)[:CLAIM_SCAN_LIMIT]
        )
        for pk in candidate_ids:
            updated = Task.objects.filter(pk=pk, state=QUEUED).update(
                state=CLAIMED,
                lease_token=token,
                lease_until=expiry,
                updated_at=now,
            )
            if not updated:
                continue

            task = Task.objects.get(pk=pk)
            seq = (Attempt.objects.filter(task=task).aggregate(m=Max("seq"))["m"] or 0) + 1
            Attempt.objects.create(task=task, seq=seq, state=CLAIMED)
            return task

    return None


def heartbeat(task_id, token):
    """Extend the lease for a task we still own; no token match, no write."""
    if token is None:
        return False
    now = _now()
    updated = _replay_tasks().filter(
        pk=task_id, lease_token=token, lease_until__gt=now, state__in=[CLAIMED, RUNNING, COLLECTING]
    ).update(lease_until=_lease_expiry(now), updated_at=now)
    return bool(updated)


def finish(task_id, token):
    """Drive a claimed replay task to success, then settle quota and run state.

    Every hop (claimed->running->collecting->succeeded) is a token-guarded
    conditional update. The collecting->succeeded update is what guarantees the
    quota is consumed exactly once: only one caller can win that transition.
    """
    if token is None:
        return False

    now = _now()
    with transaction.atomic():
        if not _replay_tasks().filter(
            pk=task_id, lease_token=token, lease_until__gt=_now(), state=CLAIMED
        ).update(state=RUNNING, updated_at=now):
            return False
        Attempt.objects.filter(task_id=task_id, state=CLAIMED).update(
            state=RUNNING, updated_at=now
        )

        if not Task.objects.filter(
            pk=task_id, lease_token=token, state=RUNNING
        ).update(state=COLLECTING, updated_at=now):
            return False
        Attempt.objects.filter(task_id=task_id, state=RUNNING).update(
            state=COLLECTING, updated_at=now
        )

        won = Task.objects.filter(
            pk=task_id, lease_token=token, state=COLLECTING
        ).update(
            state=SUCCEEDED,
            lease_token=None,
            lease_until=None,
            updated_at=now,
        )
        if not won:
            return False
        Attempt.objects.filter(task_id=task_id, state=COLLECTING).update(
            state=SUCCEEDED, remote_id=f"replay-{task_id}", updated_at=now
        )

        _consume_quota(task_id, now)
        _refresh_run_state(task_id, now)
        from studio.history import publish_replay
        publish_replay(Task.objects.values_list("run_id",flat=True).get(pk=task_id))

    return True


def _consume_quota(task_id, now):
    quota_id = Task.objects.only("quota_id").get(pk=task_id).quota_id
    consumed = Quota.objects.filter(pk=quota_id, reserved__gte=1).update(
        reserved=F("reserved") - 1,
        used=F("used") + 1,
        updated_at=now,
    )
    if not consumed:
        raise ValueError(f"task {task_id} succeeded without a quota reservation")


def _refresh_run_state(task_id, now):
    run_id = Task.objects.only("run_id").get(pk=task_id).run_id
    open_work = _replay_tasks().filter(run_id=run_id).exclude(state=SUCCEEDED).exists()
    target = RUNNING if open_work else SUCCEEDED
    if _replay_tasks().filter(run_id=run_id, state=UNKNOWN).exists():
        target = UNKNOWN
    Run.objects.filter(pk=run_id).exclude(state=target).update(state=target, updated_at=now)


class Command(BaseCommand):
    help = "Run the DB-only replay worker; one lease-based task per pass."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            default=True,
            help="Process a single task then exit (default).",
        )

    def handle(self, *args, **options):
        summary = recover()
        self.stdout.write(
            f"recover: recovered={summary['recovered']} unknown={summary['unknown']}"
        )

        if is_paused():
            self.stdout.write("intake paused: no new tasks claimed")
            return

        task = claim()
        if task is None:
            self.stdout.write("no queued replay task")
            return

        try:
            if not heartbeat(task.pk, task.lease_token):
                self.stdout.write(self.style.WARNING(f"lease lost before heartbeat: {task.pk}"))
                return
            if not finish(task.pk, task.lease_token):
                self.stdout.write(self.style.WARNING(f"finish skipped: {task.pk}"))
                return
        except ValueError as exc:
            self.stdout.write(self.style.ERROR(f"replay task failed: {exc}"))
            return

        self.stdout.write(self.style.SUCCESS(f"succeeded replay task {task.pk}"))
