"""The task control writers under the row lock: request_cancel (WP-3.2f1 #101, #111, #112, R-F8),
request_pause, request_resume and retry_target (WP-3.2f2 #104, #106-#108, P2, P4, P8-P10, R-G1, R-G2, R-G4,
R-G5, R-W1-R-W3, D3, F2, F12, I-1)."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine
from structlog.testing import capture_logs

from app.agents import readiness
from app.core import db as db_module
from app.core.audit import AuditWriter
from app.core.db import make_sessionmaker
from app.core.errors import AppError
from app.core.events import emit_task_event
from app.core.rbac import RoleGrant
from app.core.redaction import Redactor
from app.core.security import hash_password
from app.models.audit import AuditEvent
from app.models.identity import User
from app.models.projects import Project
from app.models.tasks import Task, TaskEvent
from app.sandbox.client import FakeSandboxClient, SandboxError, SandboxUnavailable
from app.services import task_control
from app.services.project_tasks import cancel_open_tasks
from app.services.projects import Actor as ApiActor
from app.services.task_control import (
    CANCEL_UNCONFIRMED_MESSAGE,
    TaskControlEnv,
    cancel_task,
    pause_task,
    resume_task,
)
from app.workflow.control import (
    CancelDecision,
    PauseOutcome,
    ResumeDecision,
    request_cancel,
    request_pause,
    request_resume,
)
from app.workflow.dispatch import Dispatcher
from app.workflow.states import PAUSABLE, RESUMABLE, Actor, TaskStatus, fail_task, transition
from tests.conftest import reset_data
from tests.task_control_fakes import RecordingDispatcher

AUDIT = AuditWriter(Redactor())
ACTOR = Actor("user", "user-1")
ENGINE_ACTOR = Actor("system", "engine")
IP = "198.51.100.4"


@pytest.fixture
async def make_task(engine: AsyncEngine):  # type: ignore[no-untyped-def]
    await reset_data(engine)
    async with make_sessionmaker(engine)() as session:
        owner = User(email="owner@example.test", display_name="O", password_hash=hash_password("x" * 12))
        session.add(owner)
        await session.flush()
        project = Project(owner_id=owner.id, name="P", slug="p", workspace_ref="p")
        session.add(project)
        await session.commit()
        owner_id, project_id = owner.id, project.id

    async def create(
        status: str,
        lease: str | None = None,
        *,
        flag: bool = False,
        pause_flag: bool = False,
        status_reason: str | None = None,
        checkpoint: dict[str, Any] | None = None,
        error_code: str | None = None,
    ) -> uuid.UUID:
        async with make_sessionmaker(engine)() as session:
            task = Task(
                project_id=project_id, title="t", prompt="p", workflow_type="create", created_by=owner_id
            )
            session.add(task)
            await session.flush()
            # Test setup: place the task directly (past the writer backstop).
            await session.execute(text("SELECT set_config('kk.status_writer', 'transition', true)"))
            await session.execute(
                text(
                    "UPDATE tasks SET status = :s, cancel_requested = :c, pause_requested = :p, "
                    "status_reason = :r, checkpoint = CAST(CAST(:k AS text) AS jsonb), "
                    "error_code = CAST(:e AS text), "
                    "error_message = CASE WHEN CAST(:e AS text) IS NULL THEN NULL ELSE 'it broke' END, "
                    "lease_owner = CASE WHEN CAST(:l AS text) IS NULL THEN NULL ELSE 'w-old' END, "
                    "lease_expires_at = now() + CAST(CAST(:l AS text) AS interval) WHERE id = :id"
                ),
                {
                    "s": status,
                    "c": flag,
                    "p": pause_flag,
                    "r": status_reason,
                    "k": json.dumps(checkpoint if checkpoint is not None else {}),
                    "e": error_code,
                    "l": lease,
                    "id": task.id,
                },
            )
            await session.commit()
            return task.id

    create.project_id = project_id  # type: ignore[attr-defined]
    create.owner_id = owner_id  # type: ignore[attr-defined]
    return create


async def cancel(engine: AsyncEngine, task_id: uuid.UUID, reason: str | None = None) -> CancelDecision:
    async with make_sessionmaker(engine)() as session:
        decision = await request_cancel(session, task_id, actor=ACTOR, audit=AUDIT, reason=reason, ip=IP)
        await session.commit()
    return decision


async def pause(engine: AsyncEngine, task_id: uuid.UUID) -> PauseOutcome:
    async with make_sessionmaker(engine)() as session:
        outcome = await request_pause(session, task_id, actor=ACTOR, audit=AUDIT, ip=IP)
        await session.commit()
    return outcome


async def resume(engine: AsyncEngine, task_id: uuid.UUID) -> ResumeDecision:
    async with make_sessionmaker(engine)() as session:
        decision = await request_resume(session, task_id, actor=ACTOR, audit=AUDIT, ip=IP)
        await session.commit()
    return decision


async def row(engine: AsyncEngine, task_id: uuid.UUID) -> tuple[str, bool, int]:
    async with engine.connect() as conn:
        r = (
            await conn.execute(
                text("SELECT status, cancel_requested, version FROM tasks WHERE id = :id"), {"id": task_id}
            )
        ).one()
    return r.status, r.cancel_requested, r.version


async def audits(engine: AsyncEngine, task_id: uuid.UUID, action: str) -> list[AuditEvent]:
    async with make_sessionmaker(engine)() as session:
        return list(
            (
                await session.scalars(
                    select(AuditEvent).where(
                        AuditEvent.action == action, AuditEvent.resource_id == str(task_id)
                    )
                )
            ).all()
        )


async def test_queued_is_cancelled_now(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="queued", cancelled_now=True, kill=False, noop=False)
    assert (await row(engine, task_id))[:2] == ("cancelled", True)
    assert len(await audits(engine, task_id, "task.cancel_requested")) == 1


async def test_running_with_a_live_lease_only_sets_the_flag(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    _, _, version = await row(engine, task_id)
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="running", cancelled_now=False, kill=True, noop=False)
    assert await row(engine, task_id) == ("running", True, version)  # flag without a version bump (R-F8)
    events = await audits(engine, task_id, "task.cancel_requested")
    assert len(events) == 1 and events[0].actor_id == "user-1" and events[0].result == "success"
    assert events[0].project_id == make_task.project_id


async def test_running_with_a_dead_lease_is_cancelled_now(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "-5 seconds")
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="running", cancelled_now=True, kill=True, noop=False)
    assert (await row(engine, task_id))[:2] == ("cancelled", True)


async def test_draft_with_a_live_lease_only_sets_the_flag(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("draft", "60 seconds")
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="draft", cancelled_now=False, kill=True, noop=False)
    assert (await row(engine, task_id))[:2] == ("draft", True)


async def test_cancelled_is_a_noop_without_audit(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("cancelled")
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="cancelled", cancelled_now=False, kill=False, noop=True)
    assert await audits(engine, task_id, "task.cancel_requested") == []


@pytest.mark.parametrize("status", ["completed", "rejected"])
async def test_completed_or_rejected_is_refused(engine: AsyncEngine, make_task: Any, status: str) -> None:
    task_id = await make_task(status)
    with pytest.raises(AppError) as caught:
        await cancel(engine, task_id)
    assert caught.value.code == "INVALID_TRANSITION"
    assert caught.value.http_status == 409
    assert caught.value.details == [{"from": status, "to": "cancelled"}]
    assert await audits(engine, task_id, "task.cancel_requested") == []


async def test_a_second_call_on_a_leased_task_writes_no_second_audit(
    engine: AsyncEngine, make_task: Any
) -> None:
    task_id = await make_task("running", "60 seconds")
    await cancel(engine, task_id)
    again = await cancel(engine, task_id)
    assert again == CancelDecision(status_before="running", cancelled_now=False, kill=True, noop=False)
    assert len(await audits(engine, task_id, "task.cancel_requested")) == 1


async def test_the_reason_is_redacted_and_bounded(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    secret = "sk-test-" + "abc123"
    async with make_sessionmaker(engine)() as session:
        await request_cancel(
            session,
            task_id,
            actor=ACTOR,
            audit=AuditWriter(Redactor([secret])),
            reason=f"leaked {secret} " + "x" * 400,
            ip=IP,
        )
        await session.commit()
    (event,) = await audits(engine, task_id, "task.cancel_requested")
    reason = event.metadata_["reason"]
    assert secret not in reason and len(reason) <= 200


async def test_no_reason_means_no_metadata_key(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    await cancel(engine, task_id)
    (event,) = await audits(engine, task_id, "task.cancel_requested")
    assert "reason" not in event.metadata_


async def test_cancel_open_tasks_sets_the_flag(engine: AsyncEngine, make_task: Any) -> None:
    leased = await make_task("running", "60 seconds")
    queued = await make_task("queued")
    done = await make_task("completed")
    async with make_sessionmaker(engine)() as session:
        count = await cancel_open_tasks(
            session,
            make_task.project_id,
            reason="project deleted",
            actor=Actor("system", "delete"),
            audit=AUDIT,
        )
        await session.commit()
    assert count == 2
    assert (await row(engine, leased))[:2] == ("cancelled", True)
    assert (await row(engine, queued))[:2] == ("cancelled", True)
    assert (await row(engine, done))[:2] == ("completed", False)


async def test_a_flagged_task_whose_lease_died_is_cancelled_now(engine: AsyncEngine, make_task: Any) -> None:
    """R-W1: the direct transition of an already flagged task is the API's own act, so it is audited."""
    task_id = await make_task("running", "-5 seconds", flag=True)
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="running", cancelled_now=True, kill=True, noop=False)
    assert (await row(engine, task_id))[:2] == ("cancelled", True)
    (event,) = await audits(engine, task_id, "task.cancel_requested")
    assert (event.ip, event.correlation_id, event.result) == (IP, f"task:{task_id}", "success")


# --- request_pause / request_resume / retry_target (WP-3.2f2) ----------------------------------------------

CONTROL_AUDITS = [
    "task.pause_requested",
    "task.resume_requested",
    "task.cancel_requested",
    "task.status_changed",
]
OLD_AT = "2000-01-01T00:00:00+00:00"
PLANNED_STEPS = ["intake", "context", "plan"]


async def snapshot(engine: AsyncEngine, task_id: uuid.UUID) -> dict[str, Any]:
    """What a refused control call must leave as it was: the row, its event count and the control audits."""
    async with engine.connect() as conn:
        r = (
            await conn.execute(
                text(
                    "SELECT status, status_reason, version, checkpoint, error_code, error_message, "
                    "pause_requested, cancel_requested, lease_owner, lease_expires_at, event_seq, "
                    "completed_at, "
                    "(SELECT count(*) FROM audit_events WHERE resource_id = :rid AND action = ANY(:actions)) "
                    "AS control_audits FROM tasks WHERE id = :id"
                ),
                {"id": task_id, "rid": str(task_id), "actions": CONTROL_AUDITS},
            )
        ).one()
    return dict(r._mapping)


async def db_now(engine: AsyncEngine) -> datetime:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT clock_timestamp()"))).scalar_one()


async def fail(engine: AsyncEngine, task_id: uuid.UUID, code: str) -> None:
    """A real ``-> failed`` through ``fail_task``: the status event the retry route reads."""
    async with make_sessionmaker(engine)() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        await fail_task(session, task, error_code=code, message="it broke", actor=ENGINE_ACTOR, audit=AUDIT)
        await session.commit()


async def plant(engine: AsyncEngine, task_id: uuid.UUID, payloads: list[Any]) -> None:
    """Hand-made ``task.status_changed`` payloads, oldest first; a non-dict one goes in by raw SQL."""
    async with make_sessionmaker(engine)() as session:
        for payload in payloads:
            if isinstance(payload, dict):
                await emit_task_event(
                    session, None, task_id, "task.status_changed", payload, redactor=AUDIT.redactor
                )
                continue
            seq = (
                await session.execute(
                    text("UPDATE tasks SET event_seq = event_seq + 1 WHERE id = :id RETURNING event_seq"),
                    {"id": task_id},
                )
            ).scalar_one()
            await session.execute(
                text(
                    "INSERT INTO task_events (task_id, seq, type, payload) "
                    "VALUES (:id, :seq, 'task.status_changed', CAST(CAST(:p AS text) AS jsonb))"
                ),
                {"id": task_id, "seq": seq, "p": json.dumps(payload)},
            )
        await session.commit()


async def refused(call: Awaitable[Any]) -> AppError:
    with pytest.raises(AppError) as caught:
        await call
    assert caught.value.http_status == 409
    return caught.value


# Pause


async def test_pause_flags_a_running_task_with_a_live_lease(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    before = await snapshot(engine, task_id)
    assert await pause(engine, task_id) == "flagged"
    after = await snapshot(engine, task_id)
    assert (after["status"], after["pause_requested"]) == ("running", True)
    assert after["version"] == before["version"]  # the flag is a Core UPDATE without a version bump (R-F8)
    assert after["event_seq"] == before["event_seq"]  # no status change: no event
    (event,) = await audits(engine, task_id, "task.pause_requested")
    assert (event.result, event.metadata_, event.ip, event.correlation_id) == (
        "success",
        {},
        IP,
        f"task:{task_id}",
    )
    assert (event.actor_type, event.actor_id, event.resource_type, event.project_id) == (
        "user",
        "user-1",
        "task",
        make_task.project_id,
    )


async def test_a_second_pause_under_a_live_lease_writes_no_second_audit(
    engine: AsyncEngine, make_task: Any
) -> None:
    task_id = await make_task("running", "60 seconds")
    assert await pause(engine, task_id) == "flagged"
    assert await pause(engine, task_id) == "flagged"
    assert len(await audits(engine, task_id, "task.pause_requested")) == 1


@pytest.mark.parametrize("lease", ["-5 seconds", None], ids=["dead", "none"])
async def test_running_without_a_live_lease_is_paused_now(
    engine: AsyncEngine, make_task: Any, lease: str | None
) -> None:
    """P2, R-G5: nobody holds the run, so the API writes the pause itself and empties the lease."""
    task_id = await make_task("running", lease)
    assert await pause(engine, task_id) == "paused"
    after = await snapshot(engine, task_id)
    assert (after["status"], after["status_reason"]) == ("interrupted", "paused_by_user")
    assert (after["lease_owner"], after["lease_expires_at"]) == (None, None)
    assert after["pause_requested"] is False
    (changed,) = await audits(engine, task_id, "task.status_changed")
    assert (changed.actor_type, changed.actor_id) == ("user", "user-1")
    assert changed.metadata_ == {"from": "running", "to": "interrupted", "reason": "paused_by_user"}
    assert len(await audits(engine, task_id, "task.pause_requested")) == 1


async def test_a_flagged_task_whose_lease_died_is_paused_now(engine: AsyncEngine, make_task: Any) -> None:
    """R-W1: the flag was audited by the first call; this direct transition is audited too."""
    task_id = await make_task("running", "-5 seconds", pause_flag=True)
    assert await pause(engine, task_id) == "paused"
    after = await snapshot(engine, task_id)
    assert (after["status"], after["status_reason"], after["pause_requested"]) == (
        "interrupted",
        "paused_by_user",
        False,
    )
    (event,) = await audits(engine, task_id, "task.pause_requested")
    assert (event.ip, event.correlation_id, event.metadata_) == (IP, f"task:{task_id}", {})


@pytest.mark.parametrize("lease", ["-5 seconds", None], ids=["dead", "none"])
async def test_a_direct_pause_logs_the_lease_it_found(
    engine: AsyncEngine, make_task: Any, lease: str | None
) -> None:
    """Silent M2: the direct pause empties the lease (R-G5), so its log keeps when the dead holder's lease ran
    out. Ids, a code and a timestamp only; the audit metadata stays ``{}`` (R-W1)."""
    task_id = await make_task("running", lease)
    expired = (await snapshot(engine, task_id))["lease_expires_at"]
    with capture_logs() as logs:
        assert await pause(engine, task_id) == "paused"
    own = [log for log in logs if log["event"] == "task_paused"]
    assert own == [
        {
            "event": "task_paused",
            "log_level": "info",
            "task_id": str(task_id),
            "actor": "user",
            "lease_expired_at": None if expired is None else expired.isoformat(),
        }
    ]
    assert (expired is None) == (lease is None)
    (event,) = await audits(engine, task_id, "task.pause_requested")
    assert event.metadata_ == {}


@pytest.mark.parametrize(
    ("status", "lease", "reason"),
    [("running", "60 seconds", None), ("interrupted", None, "paused_by_user")],
    ids=["flagged", "noop"],
)
async def test_only_a_direct_pause_logs_task_paused(
    engine: AsyncEngine, make_task: Any, status: str, lease: str | None, reason: str | None
) -> None:
    """Under a live lease the engine logs ``task_paused`` when it stops; a no-op logs nothing."""
    task_id = await make_task(status, lease, status_reason=reason)
    with capture_logs() as logs:
        await pause(engine, task_id)
    assert [log for log in logs if log["event"] == "task_paused"] == []


async def test_pausing_a_paused_task_is_a_noop(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("interrupted", status_reason="paused_by_user")
    before = await snapshot(engine, task_id)
    assert await pause(engine, task_id) == "noop"
    assert await snapshot(engine, task_id) == before


@pytest.mark.parametrize("status", sorted(set(TaskStatus) - PAUSABLE))
async def test_pause_outside_running_is_invalid(
    engine: AsyncEngine, make_task: Any, status: TaskStatus
) -> None:
    """F2: every status outside PAUSABLE; ``interrupted`` for another reason than a pause is not a no-op."""
    reason = "lease_expired" if status is TaskStatus.INTERRUPTED else None
    task_id = await make_task(status.value, status_reason=reason)
    before = await snapshot(engine, task_id)
    error = await refused(pause(engine, task_id))
    assert error.code == "INVALID_TRANSITION"
    assert error.details == [{"from": status.value, "to": "interrupted"}]
    assert await snapshot(engine, task_id) == before


async def test_pause_of_a_cancel_flagged_task_is_409(engine: AsyncEngine, make_task: Any) -> None:
    """P8: a cancel already asked for wins; the pause is refused, not stacked on it."""
    task_id = await make_task("running", "60 seconds", flag=True)
    before = await snapshot(engine, task_id)
    error = await refused(pause(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "cancel_requested"}])
    assert await snapshot(engine, task_id) == before


async def test_cancel_after_a_pause_flag_is_accepted(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    assert await pause(engine, task_id) == "flagged"
    decision = await cancel(engine, task_id)
    assert decision == CancelDecision(status_before="running", cancelled_now=False, kill=True, noop=False)
    after = await snapshot(engine, task_id)
    assert (after["status"], after["cancel_requested"], after["pause_requested"]) == ("running", True, True)
    error = await refused(pause(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "cancel_requested"}])


# Resume


@pytest.mark.parametrize("reason", ["lease_expired", "paused_by_user", "duration_exceeded"])
async def test_resume_moves_interrupted_to_queued_and_keeps_the_steps(
    engine: AsyncEngine, make_task: Any, reason: str
) -> None:
    """R-G4: every interrupt reason but validation_unavailable resumes; the run continues where it stopped."""
    task_id = await make_task(
        "interrupted",
        status_reason=reason,
        checkpoint={
            "completed_steps": PLANNED_STEPS,
            "dispatch": {"at": OLD_AT, "count": 2, "planning_attempts": 3},
        },
        error_code="step_interrupted",
    )
    started = await db_now(engine)
    decision = await resume(engine, task_id)
    ended = await db_now(engine)
    assert decision == ResumeDecision(TaskStatus.INTERRUPTED, TaskStatus.QUEUED)
    after = await snapshot(engine, task_id)
    assert (after["status"], after["status_reason"]) == ("queued", "resumed_by_user")
    assert (after["error_code"], after["error_message"]) == (None, None)
    checkpoint = after["checkpoint"]
    assert checkpoint["completed_steps"] == PLANNED_STEPS
    dispatch = checkpoint["dispatch"]
    assert (dispatch["count"], dispatch["planning_attempts"]) == (2, 3)
    assert started <= datetime.fromisoformat(dispatch["at"]) <= ended  # the DB clock, so the sweep finds it
    (changed,) = await events_of(engine, task_id, "task.status_changed")
    assert changed.payload == {"from": "interrupted", "to": "queued", "reason": "resumed_by_user"}
    (status_audit,) = await audits(engine, task_id, "task.status_changed")
    assert (status_audit.actor_type, status_audit.actor_id) == ("user", "user-1")
    (event,) = await audits(engine, task_id, "task.resume_requested")
    assert (event.result, event.metadata_, event.ip, event.correlation_id) == (
        "success",
        {"from": "interrupted", "to": "queued"},
        IP,
        f"task:{task_id}",
    )
    assert (event.actor_type, event.actor_id, event.resource_type, event.project_id) == (
        "user",
        "user-1",
        "task",
        make_task.project_id,
    )


async def test_resume_of_validation_unavailable_is_409(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task(
        "interrupted",
        status_reason="validation_unavailable",
        checkpoint={"completed_steps": [*PLANNED_STEPS, "implement"]},
    )
    before = await snapshot(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "validation_unavailable"}])
    assert await snapshot(engine, task_id) == before


@pytest.mark.parametrize("status", sorted(set(TaskStatus) - RESUMABLE))
async def test_resume_outside_interrupted_and_failed_is_invalid(
    engine: AsyncEngine, make_task: Any, status: TaskStatus
) -> None:
    """F2: ``planned`` and ``needs_changes`` may move to ``queued`` in ALLOWED, but not by a resume."""
    task_id = await make_task(status.value)
    before = await snapshot(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("INVALID_TRANSITION", [{"from": status.value, "to": "queued"}])
    assert await snapshot(engine, task_id) == before


async def test_resume_of_a_cancel_flagged_task_is_409(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("interrupted", status_reason="lease_expired", flag=True)
    before = await snapshot(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "cancel_requested"}])
    assert await snapshot(engine, task_id) == before


async def test_request_resume_refuses_when_no_step_remains(engine: AsyncEngine, make_task: Any) -> None:
    """R-G1 with the real PIPELINE: a queued run with nothing left to do would loop through recovery."""
    task_id = await make_task(
        "interrupted", status_reason="paused_by_user", checkpoint={"completed_steps": ["implement"]}
    )
    before = await snapshot(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "no_remaining_step"}])
    assert await snapshot(engine, task_id) == before


@pytest.mark.parametrize("source", ["interrupted", "failed"])
@pytest.mark.parametrize(
    "value", [{"x": 1}, "implement", [1], None], ids=["object", "string", "non_str_item", "null"]
)
async def test_a_malformed_completed_steps_is_409_checkpoint_invalid(
    engine: AsyncEngine, make_task: Any, source: str, value: Any
) -> None:
    """R-W2, I-8: refused before any write, from either source (the retry route is never read)."""
    await checkpoint_refused(engine, make_task, source, {"completed_steps": value})


@pytest.mark.parametrize("source", ["interrupted", "failed"])
@pytest.mark.parametrize("value", [None, "x", [1], 5], ids=["null", "string", "array", "number"])
async def test_a_dispatch_that_is_not_an_object_is_409_checkpoint_invalid(
    engine: AsyncEngine, make_task: Any, source: str, value: Any
) -> None:
    """Silent M1: ``stamp_dispatch`` would turn it into an array the sweep never finds, so a ``deferred``
    resume would never run; it is refused before any write instead, from either source."""
    await checkpoint_refused(engine, make_task, source, {"completed_steps": PLANNED_STEPS, "dispatch": value})


async def checkpoint_refused(
    engine: AsyncEngine, make_task: Any, source: str, checkpoint: dict[str, Any]
) -> None:
    """A resume (``interrupted``) or a retry (``failed`` from ``draft``) of a task with ``checkpoint`` is 409
    ``checkpoint_invalid``, logged once, and writes nothing."""
    if source == "interrupted":
        task_id = await make_task("interrupted", status_reason="lease_expired", checkpoint=checkpoint)
    else:
        task_id = await make_task("draft", checkpoint=checkpoint)
        await fail(engine, task_id, "planning_failed")  # history from draft: the retry would replan
    before = await snapshot(engine, task_id)
    with capture_logs() as logs:
        error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "checkpoint_invalid"}])
    assert await snapshot(engine, task_id) == before
    own = [log for log in logs if log["event"] == "resume_checkpoint_invalid"]
    assert own == [{"event": "resume_checkpoint_invalid", "log_level": "error", "task_id": str(task_id)}]


async def test_a_checkpoint_that_is_not_an_object_is_409_checkpoint_invalid(
    engine: AsyncEngine, make_task: Any
) -> None:
    task_id = await make_task("interrupted", status_reason="lease_expired")
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE tasks SET checkpoint = '[]'::jsonb WHERE id = :id"), {"id": task_id})
    before = await snapshot(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "checkpoint_invalid"}])
    assert await snapshot(engine, task_id) == before


async def test_retry_of_a_failed_planning_task_replans(engine: AsyncEngine, make_task: Any) -> None:
    """``failed`` from ``draft`` goes back to ``draft``; planning steps and replan keys go (R-G2, R-W3)."""
    task_id = await make_task(
        "draft",
        checkpoint={
            "completed_steps": ["intake", "context"],
            "plan": {"summary": "old"},
            "plan_approved": True,
            "clarification_questions": ["which db?"],
            "user_set": {"branch": "feature/x"},
            "dispatch": {"at": OLD_AT, "count": 2, "planning_attempts": 3},
        },
    )
    await fail(engine, task_id, "planning_failed")
    before = await snapshot(engine, task_id)
    assert before["completed_at"] is not None and before["error_code"] == "planning_failed"
    async with engine.connect() as conn:
        iteration = (
            await conn.execute(text("SELECT iteration FROM tasks WHERE id = :id"), {"id": task_id})
        ).scalar_one()
    started = await db_now(engine)
    decision = await resume(engine, task_id)
    assert decision == ResumeDecision(TaskStatus.FAILED, TaskStatus.DRAFT)
    after = await snapshot(engine, task_id)
    assert (after["status"], after["status_reason"]) == ("draft", "resumed_by_user")
    checkpoint = after["checkpoint"]
    assert checkpoint["completed_steps"] == []
    assert not {"plan", "plan_approved", "clarification_questions"} & set(checkpoint)
    assert checkpoint["user_set"] == {"branch": "feature/x"}
    dispatch = checkpoint["dispatch"]
    assert (dispatch["count"], dispatch["planning_attempts"]) == (2, 0)
    assert datetime.fromisoformat(dispatch["at"]) >= started
    assert (after["error_code"], after["error_message"], after["completed_at"]) == (None, None, None)
    async with engine.connect() as conn:
        assert (
            await conn.execute(text("SELECT iteration FROM tasks WHERE id = :id"), {"id": task_id})
        ).scalar_one() == iteration
    (event,) = await audits(engine, task_id, "task.resume_requested")
    assert event.metadata_ == {"from": "failed", "to": "draft"}


async def test_retry_of_a_failed_execution_keeps_the_steps(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task(
        "running",
        checkpoint={
            "completed_steps": PLANNED_STEPS,
            "dispatch": {"at": OLD_AT, "count": 1, "planning_attempts": 2},
        },
    )
    await fail(engine, task_id, "step_failed")
    decision = await resume(engine, task_id)
    assert decision == ResumeDecision(TaskStatus.FAILED, TaskStatus.QUEUED)
    after = await snapshot(engine, task_id)
    assert (after["status"], after["status_reason"]) == ("queued", "resumed_by_user")
    assert after["checkpoint"]["completed_steps"] == PLANNED_STEPS
    assert after["checkpoint"]["dispatch"]["planning_attempts"] == 2
    assert (after["error_code"], after["error_message"]) == (None, None)


@pytest.mark.parametrize(("phase", "expected"), [("draft", TaskStatus.DRAFT), ("running", TaskStatus.QUEUED)])
async def test_retry_after_an_approval_failure_uses_the_phase_before_the_wait(
    engine: AsyncEngine, make_task: Any, phase: str, expected: TaskStatus
) -> None:
    """N78, I-1: the route skips the approval wait to the phase before it; other events never count."""
    task_id = await make_task(phase, checkpoint={"completed_steps": PLANNED_STEPS})

    async def other(session: Any, type: str) -> None:
        await emit_task_event(session, None, task_id, type, {"step": "plan"}, redactor=AUDIT.redactor)

    async with make_sessionmaker(engine)() as session:
        task = await session.get(Task, task_id)
        assert task is not None
        await other(session, "task.step_started")
        await transition(
            session, task, TaskStatus.WAITING_APPROVAL, reason="approval", actor=ENGINE_ACTOR, audit=AUDIT
        )
        await other(session, "task.log")  # between the two status events
        await transition(session, task, TaskStatus.FAILED, reason="rejected", actor=ENGINE_ACTOR, audit=AUDIT)
        await other(session, "task.log")  # after them: the newest events are not status events
        await other(session, "task.step_started")
        await session.commit()
    decision = await resume(engine, task_id)
    assert decision == ResumeDecision(TaskStatus.FAILED, expected)


@pytest.mark.parametrize(
    ("cause", "history"),
    [
        ("last_not_failed", []),
        ("last_not_failed", [{"from": "failed", "to": "queued"}]),
        ("last_not_failed", [["to", "failed"]]),  # a payload that is not an object reads as {}
        ("approval_entry_missing", [{"from": "waiting_approval", "to": "failed"}]),
        (
            "approval_entry_missing",
            [{"from": "draft", "to": "running"}, {"from": "waiting_approval", "to": "failed"}],
        ),
        ("phase_invalid", [{"from": "bogus", "to": "failed"}]),
        ("phase_invalid", [{"to": "failed"}]),
        ("phase_invalid", [{"from": ["draft"], "to": "failed"}]),
        (
            "phase_invalid",
            [{"from": "nope", "to": "waiting_approval"}, {"from": "waiting_approval", "to": "failed"}],
        ),
    ],
    ids=[
        "no_status_event",
        "last_to_queued",
        "payload_not_an_object",
        "no_approval_entry",
        "entry_not_to_waiting_approval",
        "from_bogus",
        "from_missing",
        "from_not_a_string",
        "approval_entry_from_bogus",
    ],
)
async def test_an_unknown_retry_route_is_409(
    engine: AsyncEngine, make_task: Any, cause: str, history: list[Any]
) -> None:
    """F12: any ambiguity in the two newest status events fails closed, before any write."""
    await route_unknown(engine, make_task, history, cause)


async def route_unknown(engine: AsyncEngine, make_task: Any, history: list[Any], cause: str) -> None:
    """The retry of a ``failed`` task with ``history`` is 409 ``retry_route_unknown``, logged with ``cause``,
    and writes nothing."""
    task_id = await make_task("failed", error_code="step_failed")
    await plant(engine, task_id, history)
    before = await snapshot(engine, task_id)
    with capture_logs() as logs:
        error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "retry_route_unknown"}])
    assert await snapshot(engine, task_id) == before
    own = [log for log in logs if log["event"] == "retry_route_unknown"]
    assert own == [
        {"event": "retry_route_unknown", "log_level": "error", "task_id": str(task_id), "cause": cause}
    ]


# R-RB1: statuses with no ALLOWED edge to ``failed`` (needs_changes too: it has none either).
NOT_BEFORE_FAILED = [
    "needs_clarification",
    "planned",
    "queued",
    "needs_changes",
    "completed",
    "failed",
    "cancelled",
    "rejected",
]


@pytest.mark.parametrize("phase", NOT_BEFORE_FAILED)
async def test_an_impossible_predecessor_of_failed_is_409(
    engine: AsyncEngine, make_task: Any, phase: str
) -> None:
    """R-RB1: only a forged history says ``<phase> -> failed``; the retry fails closed (``phase_invalid``)
    instead of routing to ``queued`` past planning and its approval."""
    await route_unknown(engine, make_task, [{"from": phase, "to": "failed"}], "phase_invalid")


@pytest.mark.parametrize("phase", ["queued", "interrupted"])
async def test_an_impossible_predecessor_of_the_approval_wait_is_409(
    engine: AsyncEngine, make_task: Any, phase: str
) -> None:
    """R-RB1: ``<phase> -> waiting_approval`` has no ALLOWED edge (``interrupted`` may fail, but never waits
    for an approval), so the approval route fails closed too."""
    history = [{"from": phase, "to": "waiting_approval"}, {"from": "waiting_approval", "to": "failed"}]
    await route_unknown(engine, make_task, history, "phase_invalid")


@pytest.mark.parametrize(
    ("history", "expected"),
    [
        ([{"from": "draft", "to": "failed"}], TaskStatus.DRAFT),
        ([{"from": "running", "to": "failed"}], TaskStatus.QUEUED),
        ([{"from": "validating", "to": "failed"}], TaskStatus.QUEUED),
        ([{"from": "interrupted", "to": "failed"}], TaskStatus.QUEUED),
        (
            [{"from": "draft", "to": "waiting_approval"}, {"from": "waiting_approval", "to": "failed"}],
            TaskStatus.DRAFT,
        ),
        (
            [{"from": "running", "to": "waiting_approval"}, {"from": "waiting_approval", "to": "failed"}],
            TaskStatus.QUEUED,
        ),
        (
            [{"from": "validating", "to": "waiting_approval"}, {"from": "waiting_approval", "to": "failed"}],
            TaskStatus.QUEUED,
        ),
        (
            [
                {"from": "needs_changes", "to": "waiting_approval"},
                {"from": "waiting_approval", "to": "failed"},
            ],
            TaskStatus.QUEUED,
        ),
    ],
    ids=[
        "draft",
        "running",
        "validating",
        "interrupted",
        "approval_from_draft",
        "approval_from_running",
        "approval_from_validating",
        "approval_from_needs_changes",
    ],
)
async def test_every_possible_predecessor_routes_the_retry(
    engine: AsyncEngine, make_task: Any, history: list[Any], expected: TaskStatus
) -> None:
    """R-RB1 keeps every real route: each ALLOWED predecessor of ``failed`` (direct) or of
    ``waiting_approval`` (approval route) still restarts the task."""
    task_id = await make_task("failed", error_code="step_failed")
    await plant(engine, task_id, history)
    assert await resume(engine, task_id) == ResumeDecision(TaskStatus.FAILED, expected)


async def test_the_retry_route_reads_only_the_task_s_own_events(engine: AsyncEngine, make_task: Any) -> None:
    """N78, AG-13 I-2: another task's newer ``running -> failed`` never routes this task's retry.

    ``seq`` is per task, so the other task's status events get higher numbers than this one's single event:
    without the ``task_id`` filter the two newest events overall are the other task's.
    """
    planning = await make_task("draft")
    await fail(engine, planning, "planning_failed")  # seq 1: draft -> failed
    execution = await make_task("running", checkpoint={"completed_steps": PLANNED_STEPS})
    await plant(engine, execution, [{"from": "planned", "to": "queued"}, {"from": "queued", "to": "running"}])
    await fail(engine, execution, "step_failed")  # seq 3: running -> failed
    assert await resume(engine, planning) == ResumeDecision(TaskStatus.FAILED, TaskStatus.DRAFT)
    assert await resume(engine, execution) == ResumeDecision(TaskStatus.FAILED, TaskStatus.QUEUED)


async def test_another_task_s_failure_never_routes_a_retry(engine: AsyncEngine, make_task: Any) -> None:
    """AG-13 I-2: a task with no status event of its own fails closed, whatever another task's events say."""
    task_id = await make_task("failed", error_code="step_failed")  # placed: no status event of its own
    other = await make_task("running")
    await fail(engine, other, "step_failed")
    before = await snapshot(engine, task_id)
    with capture_logs() as logs:
        error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "retry_route_unknown"}])
    assert await snapshot(engine, task_id) == before
    own = [log for log in logs if log["event"] == "retry_route_unknown"]
    assert own == [
        {
            "event": "retry_route_unknown",
            "log_level": "error",
            "task_id": str(task_id),
            "cause": "last_not_failed",
        }
    ]


async def test_a_second_resume_is_invalid(engine: AsyncEngine, make_task: Any) -> None:
    """P10: the first resume moved the task to ``queued``; a second is an edge outside RESUMABLE."""
    task_id = await make_task("interrupted", status_reason="paused_by_user")
    await resume(engine, task_id)
    error = await refused(resume(engine, task_id))
    assert (error.code, error.details) == ("INVALID_TRANSITION", [{"from": "queued", "to": "queued"}])
    assert len(await audits(engine, task_id, "task.resume_requested")) == 1


# Both


async def _placed_for(call: str, make_task: Any) -> uuid.UUID:
    if call == "pause":
        return await make_task("running", "-5 seconds")
    return await make_task("interrupted", status_reason="lease_expired")


CALLS: dict[str, Callable[[AsyncEngine, uuid.UUID], Awaitable[Any]]] = {"pause": pause, "resume": resume}


@pytest.mark.parametrize("call", sorted(CALLS))
async def test_a_locked_row_is_busy(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    """R11: the row lock not available within lock_timeout (55P03) is 409 busy with Retry-After."""
    monkeypatch.setattr(db_module, "LOCK_TIMEOUT", "200ms")  # bound_transaction reads it at call time
    task_id = await _placed_for(call, make_task)
    before = await snapshot(engine, task_id)
    async with engine.connect() as conn, conn.begin():
        await conn.execute(text("SELECT id FROM tasks WHERE id = :id FOR UPDATE"), {"id": task_id})
        started = time.monotonic()
        error = await refused(CALLS[call](engine, task_id))
        waited = time.monotonic() - started
    assert (error.code, error.details) == ("CONFLICT", [{"reason": "busy"}])
    assert error.headers is not None and error.headers["Retry-After"] == "1"
    assert waited < 3  # the lowered lock_timeout answered, not the default
    assert await snapshot(engine, task_id) == before


@pytest.mark.parametrize("call", sorted(CALLS))
async def test_a_missing_task_is_a_lookup_error(engine: AsyncEngine, make_task: Any, call: str) -> None:
    with pytest.raises(LookupError):
        await CALLS[call](engine, uuid.uuid4())


# --- cancel_task (Task 5): authorize, request under the lock, commit, then kill outside the DB -------------

SENTINEL = "bo" + "om-secret-" + "text"


def api_actor(user_id: uuid.UUID, *grants: RoleGrant) -> ApiActor:
    return ApiActor(user_id, "o@example.test", "O", grants)


def control_env(
    engine: AsyncEngine, sandbox: FakeSandboxClient, dispatcher: Dispatcher | None = None
) -> TaskControlEnv:
    return TaskControlEnv(
        sessions=make_sessionmaker(engine), audit=AUDIT, sandbox=sandbox, dispatcher=dispatcher
    )


async def events_of(engine: AsyncEngine, task_id: uuid.UUID, type: str) -> list[TaskEvent]:
    async with make_sessionmaker(engine)() as session:
        return list(
            (
                await session.scalars(
                    select(TaskEvent).where(TaskEvent.task_id == task_id, TaskEvent.type == type)
                )
            ).all()
        )


async def test_cancel_task_kills_and_audits_a_killed_run(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_returns=1)
    result = await cancel_task(
        control_env(engine, sandbox),
        api_actor(make_task.owner_id, RoleGrant("owner", "global")),
        task_id,
        reason=None,
        iteration_max=3,
    )
    assert sandbox.killed_tasks == [task_id]
    killed = await audits(engine, task_id, "sandbox.run_killed")
    assert len(killed) == 1 and killed[0].metadata_ == {"killed": 1} and killed[0].result == "success"
    assert result.view.cancel_requested is True and result.view.task.status == "running"
    assert result.kill == "confirmed"


async def test_zero_killed_writes_no_run_killed(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_returns=0)
    result = await cancel_task(
        control_env(engine, sandbox),
        api_actor(make_task.owner_id, RoleGrant("owner", "global")),
        task_id,
        reason=None,
        iteration_max=3,
    )
    assert result.kill == "confirmed"  # the kill returned: nothing was left to stop
    assert sandbox.killed_tasks == [task_id]
    assert await audits(engine, task_id, "sandbox.run_killed") == []
    assert await audits(engine, task_id, "task.cancel_unconfirmed") == []


@pytest.mark.parametrize("error", [SandboxUnavailable, SandboxError])
async def test_a_failed_kill_marks_the_task(
    engine: AsyncEngine, make_task: Any, error: type[SandboxError]
) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_error=error(SENTINEL))
    with capture_logs() as logs:
        result = await cancel_task(
            control_env(engine, sandbox),
            api_actor(make_task.owner_id, RoleGrant("owner", "global")),
            task_id,
            reason=None,
            iteration_max=3,
        )
    assert result.view.task.status == "running" and result.view.cancel_requested is True
    assert result.kill == "unconfirmed"
    logged = await events_of(engine, task_id, "task.log")
    assert [e.payload for e in logged] == [
        {"level": "warning", "code": "cancel_unconfirmed", "message": CANCEL_UNCONFIRMED_MESSAGE}
    ]
    marks = await audits(engine, task_id, "task.cancel_unconfirmed")
    assert len(marks) == 1 and marks[0].result == "error"
    assert marks[0].metadata_ == {"error_type": error.__name__}
    assert await audits(engine, task_id, "sandbox.run_killed") == []
    assert SENTINEL not in repr(logged[0].payload) + repr(marks[0].metadata_) + repr(logs)
    own = [log for log in logs if log["event"] == "task_cancel_unconfirmed"]
    assert len(own) == 1 and own[0]["task_id"] == str(task_id) and own[0]["error_type"] == error.__name__
    assert "exc_info" not in own[0]


async def test_a_hanging_kill_times_out(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(task_control, "KILL_TIMEOUT_S", 0.2)
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_delay_s=5)
    started = time.monotonic()
    result = await cancel_task(
        control_env(engine, sandbox),
        api_actor(make_task.owner_id, RoleGrant("owner", "global")),
        task_id,
        reason=None,
        iteration_max=3,
    )
    assert time.monotonic() - started < 1
    assert result.view.task.status == "running" and result.kill == "unconfirmed"
    marks = await audits(engine, task_id, "task.cancel_unconfirmed")
    assert len(marks) == 1 and marks[0].metadata_ == {"error_type": "TimeoutError"}
    assert len(await events_of(engine, task_id, "task.log")) == 1


async def test_no_kill_for_a_queued_task(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    sandbox = FakeSandboxClient(kill_returns=1)
    result = await cancel_task(
        control_env(engine, sandbox),
        api_actor(make_task.owner_id, RoleGrant("owner", "global")),
        task_id,
        reason="not needed",
        iteration_max=3,
    )
    assert sandbox.killed_tasks == []
    assert result.view.task.status == "cancelled" and result.view.cancel_requested is True
    assert result.kill == "not_needed"
    assert await audits(engine, task_id, "sandbox.run_killed") == []


async def test_out_of_scope_is_not_found(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    sandbox = FakeSandboxClient()
    with pytest.raises(AppError) as caught:
        await cancel_task(
            control_env(engine, sandbox), api_actor(uuid.uuid4()), task_id, reason=None, iteration_max=3
        )
    assert caught.value.http_status == 404
    with pytest.raises(AppError) as missing:
        await cancel_task(
            control_env(engine, sandbox),
            api_actor(make_task.owner_id, RoleGrant("owner", "global")),
            uuid.uuid4(),
            reason=None,
            iteration_max=3,
        )
    assert missing.value.http_status == 404
    assert (await row(engine, task_id))[:2] == ("queued", False)
    assert sandbox.killed_tasks == []


async def test_reader_is_forbidden(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("queued")
    sandbox = FakeSandboxClient()
    reader = api_actor(uuid.uuid4(), RoleGrant("readonly", f"project:{make_task.project_id}"))
    with pytest.raises(AppError) as caught:
        await cancel_task(control_env(engine, sandbox), reader, task_id, reason=None, iteration_max=3)
    assert caught.value.http_status == 403
    assert (await row(engine, task_id))[:2] == ("queued", False)
    assert sandbox.killed_tasks == []


async def test_an_unexpected_kill_error_is_marked_without_leaking(
    engine: AsyncEngine, make_task: Any
) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_error=RuntimeError(SENTINEL))
    with capture_logs() as logs:
        result = await cancel_task(
            control_env(engine, sandbox),
            api_actor(make_task.owner_id, RoleGrant("owner", "global")),
            task_id,
            reason=None,
            iteration_max=3,
        )
    assert result.view.task.status == "running" and result.view.cancel_requested is True
    assert result.kill == "unconfirmed"
    logged = await events_of(engine, task_id, "task.log")
    marks = await audits(engine, task_id, "task.cancel_unconfirmed")
    assert len(logged) == 1 and len(marks) == 1
    assert marks[0].metadata_ == {"error_type": "RuntimeError"} and marks[0].result == "error"
    assert SENTINEL not in repr(logged[0].payload) + repr(marks[0].metadata_) + repr(logs)


async def test_a_cancelled_kill_propagates(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_error=asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(
            cancel_task(
                control_env(engine, sandbox),
                api_actor(make_task.owner_id, RoleGrant("owner", "global")),
                task_id,
                reason=None,
                iteration_max=3,
            ),
            timeout=5,
        )


@pytest.mark.parametrize(
    ("kill_returns", "kill_error", "record", "kill"),
    [(1, None, "run_killed", "confirmed"), (0, SandboxUnavailable("x"), "cancel_unconfirmed", "unconfirmed")],
)
async def test_a_record_failure_after_commit_is_logged_and_swallowed(
    engine: AsyncEngine,
    make_task: Any,
    monkeypatch: pytest.MonkeyPatch,
    kill_returns: int,
    kill_error: BaseException | None,
    record: str,
    kill: str,
) -> None:
    task_id = await make_task("running", "60 seconds")
    sandbox = FakeSandboxClient(kill_returns=kill_returns, kill_error=kill_error)
    env = control_env(engine, sandbox)
    real_write = AUDIT.write

    async def failing_write(session: Any, **fields: Any) -> int:
        if fields["action"] in {"sandbox.run_killed", "task.cancel_unconfirmed"}:
            raise ConnectionError(SENTINEL)
        return await real_write(session, **fields)

    monkeypatch.setattr(AUDIT, "write", failing_write)
    with capture_logs() as logs:
        result = await cancel_task(
            env,
            api_actor(make_task.owner_id, RoleGrant("owner", "global")),
            task_id,
            reason=None,
            iteration_max=3,
        )
    assert result.view.cancel_requested is True and result.view.task.status == "running"
    assert result.kill == kill
    own = [log for log in logs if log["event"] == "task_cancel_record_failed"]
    assert len(own) == 1
    assert own[0]["task_id"] == str(task_id) and own[0]["record"] == record
    assert own[0]["log_level"] == "error"
    assert own[0]["error_type"] == "ConnectionError" and "exc_info" not in own[0]
    assert own[0].get("kill_error_type") == ("SandboxUnavailable" if kill_error is not None else None)
    assert SENTINEL not in repr(logs)


async def test_every_cancel_audit_carries_the_ip_and_the_correlation_id(
    engine: AsyncEngine, make_task: Any
) -> None:
    """AG-13 L4: the three cancel audits carry the caller's ip and ``task:<id>`` as correlation id."""
    killed = await make_task("running", "60 seconds")
    unkillable = await make_task("running", "60 seconds")
    actor = ApiActor(
        make_task.owner_id, "o@example.test", "O", (RoleGrant("owner", "global"),), ip="203.0.113.7"
    )
    await cancel_task(
        control_env(engine, FakeSandboxClient(kill_returns=1)), actor, killed, reason=None, iteration_max=3
    )
    await cancel_task(
        control_env(engine, FakeSandboxClient(kill_error=SandboxUnavailable("x"))),
        actor,
        unkillable,
        reason=None,
        iteration_max=3,
    )
    async with make_sessionmaker(engine)() as session:
        rows = (
            await session.scalars(
                select(AuditEvent).where(
                    AuditEvent.resource_id.in_([str(killed), str(unkillable)]),
                    AuditEvent.action.in_(
                        ["task.cancel_requested", "sandbox.run_killed", "task.cancel_unconfirmed"]
                    ),
                )
            )
        ).all()
    assert sorted((row.resource_id, row.action) for row in rows) == sorted(
        [
            (str(killed), "task.cancel_requested"),
            (str(killed), "sandbox.run_killed"),
            (str(unkillable), "task.cancel_requested"),
            (str(unkillable), "task.cancel_unconfirmed"),
        ]
    )
    assert [(row.ip, row.correlation_id) for row in rows] == [
        ("203.0.113.7", f"task:{row.resource_id}") for row in rows
    ]


# --- pause_task and resume_task (WP-3.2f2 Task 5): the service, and the enqueue after the commit ------------

PAUSE_IP = "203.0.113.7"
STEPS = {"completed_steps": PLANNED_STEPS}


def set_gate(monkeypatch: pytest.MonkeyPatch, open_: bool) -> None:
    monkeypatch.setattr(readiness, "RUNTIMES_AVAILABLE", {"agent_runtime": False, "workflow_engine": open_})


def ip_actor(user_id: uuid.UUID, *grants: RoleGrant) -> ApiActor:
    return ApiActor(user_id, "o@example.test", "O", grants, ip=PAUSE_IP)


def owner_of(make_task: Any) -> ApiActor:
    return ip_actor(make_task.owner_id, RoleGrant("owner", "global"))


async def test_pause_task_answers_the_fresh_view(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("running", "60 seconds")
    set_gate(monkeypatch, False)
    view = await pause_task(
        control_env(engine, FakeSandboxClient()), owner_of(make_task), task_id, iteration_max=3
    )
    assert view.pause_requested is True and view.task.status == "running"
    assert (await row(engine, task_id))[0] == "running"


async def test_pause_task_is_not_gated_and_ignores_the_project_status(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("running", "60 seconds")
    set_gate(monkeypatch, False)
    async with make_sessionmaker(engine)() as session:
        await session.execute(
            text("UPDATE projects SET status = 'archived' WHERE id = :p"), {"p": make_task.project_id}
        )
        await session.commit()
    view = await pause_task(
        control_env(engine, FakeSandboxClient()), owner_of(make_task), task_id, iteration_max=3
    )
    assert view.pause_requested is True


async def test_pause_task_out_of_scope_is_not_found(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    env = control_env(engine, FakeSandboxClient())
    for who, target in [(ip_actor(uuid.uuid4()), task_id), (owner_of(make_task), uuid.uuid4())]:
        with pytest.raises(AppError) as caught:
            await pause_task(env, who, target, iteration_max=3)
        assert caught.value.http_status == 404
    assert (await snapshot(engine, task_id))["pause_requested"] is False


async def test_pause_task_reader_is_forbidden(engine: AsyncEngine, make_task: Any) -> None:
    task_id = await make_task("running", "60 seconds")
    reader = ip_actor(uuid.uuid4(), RoleGrant("readonly", f"project:{make_task.project_id}"))
    with pytest.raises(AppError) as caught:
        await pause_task(control_env(engine, FakeSandboxClient()), reader, task_id, iteration_max=3)
    assert caught.value.http_status == 403
    assert (await snapshot(engine, task_id))["pause_requested"] is False


@pytest.mark.parametrize(
    ("status", "lease", "reason", "outcome"),
    [
        ("running", "60 seconds", None, "flagged"),
        ("running", "-5 seconds", None, "paused"),
        ("interrupted", None, "paused_by_user", "noop"),
    ],
    ids=["flagged", "paused", "noop"],
)
async def test_pause_task_logs_the_outcome(
    engine: AsyncEngine, make_task: Any, status: str, lease: str | None, reason: str | None, outcome: str
) -> None:
    """Silent M2: what ``request_pause`` did is logged, not dropped."""
    task_id = await make_task(status, lease, status_reason=reason)
    with capture_logs() as logs:
        await pause_task(
            control_env(engine, FakeSandboxClient()), owner_of(make_task), task_id, iteration_max=3
        )
    own = [log for log in logs if log["event"] == "task_pause_requested"]
    assert own == [
        {"event": "task_pause_requested", "log_level": "info", "task_id": str(task_id), "outcome": outcome}
    ]


async def test_resume_task_is_gated_before_anything(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    set_gate(monkeypatch, False)
    dispatcher = RecordingDispatcher()
    env = control_env(engine, FakeSandboxClient(), dispatcher)
    before = await snapshot(engine, task_id)
    for target in (task_id, uuid.uuid4()):
        with pytest.raises(AppError) as caught:
            await resume_task(env, owner_of(make_task), target, iteration_max=3)
        assert caught.value.http_status == 503
        assert caught.value.details == [{"reason": "workflow_engine_unavailable"}]
    assert await snapshot(engine, task_id) == before
    assert await audits(engine, task_id, "task.resume_requested") == []
    assert dispatcher.sent == []


@pytest.mark.parametrize(
    ("project_status", "reason"),
    [("archived", "project_archived"), ("deleting_pending_approval", "project_not_active")],
)
async def test_resume_task_requires_an_active_project(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch, project_status: str, reason: str
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    async with make_sessionmaker(engine)() as session:
        await session.execute(
            text("UPDATE projects SET status = :s WHERE id = :p"),
            {"s": project_status, "p": make_task.project_id},
        )
        await session.commit()
    dispatcher = RecordingDispatcher()
    before = await snapshot(engine, task_id)
    with pytest.raises(AppError) as caught:
        await resume_task(
            control_env(engine, FakeSandboxClient(), dispatcher),
            owner_of(make_task),
            task_id,
            iteration_max=3,
        )
    assert caught.value.http_status == 409 and caught.value.details == [{"reason": reason}]
    assert await snapshot(engine, task_id) == before
    assert await audits(engine, task_id, "task.resume_requested") == []
    assert dispatcher.sent == []


class _ObservingDispatcher(RecordingDispatcher):
    """Reads the task's status from a new session at the moment of the enqueue."""

    def __init__(self, engine: AsyncEngine) -> None:
        super().__init__()
        self._engine = engine
        self.seen: list[str] = []

    async def enqueue_task(self, task_id: uuid.UUID) -> None:
        self.seen.append((await row(self._engine, task_id))[0])
        await super().enqueue_task(task_id)


async def test_resume_task_sends_after_the_commit(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    dispatcher = _ObservingDispatcher(engine)
    result = await resume_task(
        control_env(engine, FakeSandboxClient(), dispatcher), owner_of(make_task), task_id, iteration_max=3
    )
    assert dispatcher.seen == ["queued"]
    assert result.dispatch == "sent" and dispatcher.sent == [task_id]
    assert result.view.task.status == "queued"
    assert result.view.task.checkpoint["completed_steps"] == PLANNED_STEPS


async def test_resume_task_without_a_dispatcher_is_deferred(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    with capture_logs() as logs:
        result = await resume_task(
            control_env(engine, FakeSandboxClient()), owner_of(make_task), task_id, iteration_max=3
        )
    assert result.dispatch == "deferred" and result.view.task.status == "queued"
    skipped = [log for log in logs if log["event"] == "resume_enqueue_skipped"]
    assert len(skipped) == 1 and skipped[0]["task_id"] == str(task_id)
    assert skipped[0]["log_level"] == "warning"


async def test_a_failed_enqueue_is_deferred_without_leaking(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    dispatcher = RecordingDispatcher(raises=RuntimeError(SENTINEL))
    with capture_logs() as logs:
        result = await resume_task(
            control_env(engine, FakeSandboxClient(), dispatcher),
            owner_of(make_task),
            task_id,
            iteration_max=3,
        )
    assert result.dispatch == "deferred" and (await row(engine, task_id))[0] == "queued"
    failed = [log for log in logs if log["event"] == "resume_enqueue_failed"]
    assert len(failed) == 1 and failed[0]["error_type"] == "RuntimeError"
    assert failed[0]["task_id"] == str(task_id) and failed[0]["log_level"] == "error"
    assert "exc_info" not in failed[0]
    assert SENTINEL not in repr(logs)


async def test_a_hanging_enqueue_times_out(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    monkeypatch.setattr(task_control, "ENQUEUE_TIMEOUT_S", 0.2)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    dispatcher = RecordingDispatcher(delay_s=5)
    started = time.monotonic()
    with capture_logs() as logs:
        result = await resume_task(
            control_env(engine, FakeSandboxClient(), dispatcher),
            owner_of(make_task),
            task_id,
            iteration_max=3,
        )
    assert time.monotonic() - started < 1.5
    assert result.dispatch == "deferred" and (await row(engine, task_id))[0] == "queued"
    events = [log["event"] for log in logs]
    assert events.count("resume_enqueue_failed") == 1
    assert "resume_enqueue_cancelled" not in events  # F1: a timeout is a failure, never a cancellation
    failed = next(log for log in logs if log["event"] == "resume_enqueue_failed")
    assert failed["error_type"] == "TimeoutError"


async def test_a_cancelled_enqueue_propagates(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)
    dispatcher = RecordingDispatcher(raises=asyncio.CancelledError())
    with capture_logs() as logs, pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(
            resume_task(
                control_env(engine, FakeSandboxClient(), dispatcher),
                owner_of(make_task),
                task_id,
                iteration_max=3,
            ),
            timeout=5,
        )
    cancelled = [log for log in logs if log["event"] == "resume_enqueue_cancelled"]
    assert len(cancelled) == 1 and cancelled[0]["task_id"] == str(task_id)
    assert cancelled[0]["log_level"] == "warning"
    assert "resume_enqueue_failed" not in [log["event"] for log in logs]
    assert (await row(engine, task_id))[0] == "queued"


async def test_resume_logs_in_order(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """L4: ``task_resumed`` is logged before the enqueue, ``task_resume_dispatched`` after it."""
    set_gate(monkeypatch, True)
    task_id = await make_task("interrupted", checkpoint=STEPS)

    class Counting(RecordingDispatcher):
        at_call: int | None = None

        async def enqueue_task(self, task_id: uuid.UUID) -> None:
            self.at_call = len(logs)
            await super().enqueue_task(task_id)

    dispatcher = Counting()
    with capture_logs() as logs:
        await resume_task(
            control_env(engine, FakeSandboxClient(), dispatcher),
            owner_of(make_task),
            task_id,
            iteration_max=3,
        )
    names = [log["event"] for log in logs]
    assert dispatcher.at_call is not None
    assert "task_resumed" in names[: dispatcher.at_call]
    assert "task_resume_dispatched" not in names[: dispatcher.at_call]
    resumed = next(log for log in logs if log["event"] == "task_resumed")
    assert resumed["task_id"] == str(task_id) and resumed["from"] == "interrupted"
    assert resumed["to"] == "queued"
    done = next(log for log in logs if log["event"] == "task_resume_dispatched")
    assert done["task_id"] == str(task_id) and done["dispatch"] == "sent"
    assert names.index("task_resume_dispatched") > dispatcher.at_call - 1


async def test_every_pause_and_resume_audit_carries_the_ip_and_the_correlation_id(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """LOW-1: through the services, with a real actor ip."""
    set_gate(monkeypatch, True)
    running = await make_task("running", "60 seconds")
    interrupted = await make_task("interrupted", checkpoint=STEPS)
    env = control_env(engine, FakeSandboxClient(), RecordingDispatcher())
    await pause_task(env, owner_of(make_task), running, iteration_max=3)
    await resume_task(env, owner_of(make_task), interrupted, iteration_max=3)
    rows = [
        *await audits(engine, running, "task.pause_requested"),
        *await audits(engine, interrupted, "task.resume_requested"),
    ]
    assert sorted(r.action for r in rows) == ["task.pause_requested", "task.resume_requested"]
    for r in rows:
        assert (r.ip, r.correlation_id, r.result) == (PAUSE_IP, f"task:{r.resource_id}", "success")
        assert (r.actor_type, r.actor_id) == ("user", str(make_task.owner_id))


async def all_audits(engine: AsyncEngine, task_id: uuid.UUID) -> list[AuditEvent]:
    async with make_sessionmaker(engine)() as session:
        return list(
            (await session.scalars(select(AuditEvent).where(AuditEvent.resource_id == str(task_id)))).all()
        )


async def test_pause_and_resume_audits_name_the_requesting_user(
    engine: AsyncEngine, make_task: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AG-13 I-1 (T10): every audit of a direct pause and of the resume names the user who asked.

    The caller is a project developer, neither the task's creator nor the project owner, so an audit in
    their name, or in the engine's, cannot pass for it.
    """
    set_gate(monkeypatch, True)
    task_id = await make_task("running", "-5 seconds", checkpoint=STEPS)  # no live lease: a direct pause
    developer = ip_actor(uuid.uuid4(), RoleGrant("developer", f"project:{make_task.project_id}"))
    env = control_env(engine, FakeSandboxClient(), RecordingDispatcher())
    await pause_task(env, developer, task_id, iteration_max=3)
    await resume_task(env, developer, task_id, iteration_max=3)
    rows = await all_audits(engine, task_id)
    user = str(developer.user_id)
    assert sorted((r.action, r.actor_type, r.actor_id) for r in rows) == [
        ("task.pause_requested", "user", user),
        ("task.resume_requested", "user", user),
        ("task.status_changed", "user", user),
        ("task.status_changed", "user", user),
    ]
    changes = {(r.metadata_["from"], r.metadata_["to"]) for r in rows if r.action == "task.status_changed"}
    assert changes == {("running", "interrupted"), ("interrupted", "queued")}
