"""workflow.states.transition: the only writer of tasks.status (CLAUDE.md #4, ARCHITECTURE §5.1)."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.audit import AuditWriter
from app.core.db import make_sessionmaker
from app.core.errors import AppError
from app.core.redaction import Redactor
from app.core.security import hash_password
from app.models.audit import AuditEvent
from app.models.identity import User
from app.models.projects import Project
from app.models.tasks import Task, TaskEvent
from app.workflow.states import (
    ALLOWED,
    PAUSABLE,
    Actor,
    TaskStatus,
    fail_task,
    invalid_transition,
    transition,
)
from tests.conftest import reset_data
from tests.integration.test_states_transition import (  # noqa: F401 - the matrix's fixture and setup
    project,
    task_in,
)

ACTOR = Actor("system", "orchestrator")
AUDIT = AuditWriter(Redactor())


@pytest.fixture
async def task_id(engine: AsyncEngine) -> uuid.UUID:
    await reset_data(engine)
    async with make_sessionmaker(engine)() as session:
        owner = User(email="owner@example.test", display_name="O", password_hash=hash_password("x" * 12))
        session.add(owner)
        await session.flush()
        project = Project(owner_id=owner.id, name="P", slug="p", workspace_ref="p")
        session.add(project)
        await session.flush()
        task = Task(project_id=project.id, title="t", prompt="p", workflow_type="create", created_by=owner.id)
        session.add(task)
        await session.commit()
        return task.id


async def load(session: AsyncSession, task_id: uuid.UUID) -> Task:
    task = await session.get(Task, task_id, populate_existing=True)
    assert task is not None
    return task


async def walk(session: AsyncSession, task_id: uuid.UUID, *statuses: TaskStatus) -> Task:
    task = await load(session, task_id)
    for status in statuses:
        await transition(session, task, status, reason=None, actor=ACTOR, audit=AUDIT)
    await session.commit()
    return task


async def test_valid_transition_updates_row_audit_and_event(
    session: AsyncSession, task_id: uuid.UUID
) -> None:
    task = await load(session, task_id)
    await transition(session, task, TaskStatus.PLANNED, reason="plan ready", actor=ACTOR, audit=AUDIT)
    await session.commit()
    assert (task.status, task.status_reason, task.version) == ("planned", "plan ready", 2)
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.version, fresh.event_seq) == ("planned", 2, 1)
    event = await session.scalar(select(TaskEvent).where(TaskEvent.task_id == task_id))
    assert event is not None and (event.seq, event.type) == (1, "task.status_changed")
    assert event.payload == {"from": "draft", "to": "planned", "reason": "plan ready"}
    audit = await session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "task.status_changed", AuditEvent.resource_id == str(task_id)
        )
    )
    assert audit is not None
    assert (audit.actor_type, audit.actor_id, audit.resource_type) == ("system", "orchestrator", "task")
    assert audit.project_id == task.project_id
    assert audit.metadata_ == {"from": "draft", "to": "planned", "reason": "plan ready"}


async def test_invalid_transition_is_rejected_without_writes(
    session: AsyncSession, task_id: uuid.UUID
) -> None:
    task = await load(session, task_id)
    with pytest.raises(AppError) as caught:
        await transition(session, task, TaskStatus.COMPLETED, reason=None, actor=ACTOR, audit=AUDIT)
    assert (caught.value.code, caught.value.http_status) == ("INVALID_TRANSITION", 409)
    assert caught.value.details == [{"from": "draft", "to": "completed"}]
    await session.rollback()
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.version, fresh.event_seq) == ("draft", 1, 0)


async def test_concurrent_writers_one_wins(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    sessions = make_sessionmaker(engine)
    async with sessions() as first, sessions() as second:
        a = await load(first, task_id)
        b = await load(second, task_id)
        await transition(first, a, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)
        await first.commit()
        with pytest.raises(AppError) as caught:
            await transition(second, b, TaskStatus.CANCELLED, reason=None, actor=ACTOR, audit=AUDIT)
        assert (caught.value.code, caught.value.http_status) == ("VERSION_CONFLICT", 409)
        await second.rollback()
    async with sessions() as check:
        fresh = await load(check, task_id)
        assert (fresh.status, fresh.version) == ("planned", 2)


async def test_stale_task_object_conflicts(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        stale = await load(session, task_id)
    async with sessions() as other:
        await walk(other, task_id, TaskStatus.PLANNED, TaskStatus.QUEUED)
    async with sessions() as session:
        session.add(stale)
        # Locally still "draft"; draft -> planned is allowed, but the row moved on.
        with pytest.raises(AppError) as caught:
            await transition(session, stale, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)
        assert caught.value.code == "VERSION_CONFLICT"


async def test_reopen_and_remediation_increment_iteration(session: AsyncSession, task_id: uuid.UUID) -> None:
    S = TaskStatus
    task = await walk(
        session, task_id, S.PLANNED, S.QUEUED, S.RUNNING, S.VALIDATING, S.NEEDS_CHANGES, S.QUEUED
    )
    assert task.iteration == 2
    task = await walk(session, task_id, S.RUNNING, S.VALIDATING, S.COMPLETED)
    assert task.completed_at is not None
    task = await walk(session, task_id, S.QUEUED)
    assert task.iteration == 3 and task.completed_at is None


async def test_timestamps_follow_status(session: AsyncSession, task_id: uuid.UUID) -> None:
    S = TaskStatus
    task = await walk(session, task_id, S.PLANNED, S.QUEUED)
    assert task.started_at is None
    task = await walk(session, task_id, S.RUNNING)
    started = task.started_at
    assert started is not None and task.completed_at is None
    task = await walk(session, task_id, S.INTERRUPTED, S.QUEUED, S.RUNNING)
    assert task.started_at == started  # first start is kept
    task = await walk(session, task_id, S.CANCELLED)
    assert task.completed_at is not None


async def test_terminal_states_cannot_be_left(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await walk(session, task_id, TaskStatus.CANCELLED)
    with pytest.raises(AppError, match="INVALID_TRANSITION"):
        await transition(session, task, TaskStatus.QUEUED, reason=None, actor=ACTOR, audit=AUDIT)


async def test_events_count_matches_transitions(session: AsyncSession, task_id: uuid.UUID) -> None:
    S = TaskStatus
    await walk(session, task_id, S.PLANNED, S.QUEUED, S.RUNNING)
    count = await session.scalar(
        select(func.count()).select_from(TaskEvent).where(TaskEvent.task_id == task_id)
    )
    seqs = (await session.scalars(select(TaskEvent.seq).where(TaskEvent.task_id == task_id))).all()
    assert count == 3 and sorted(seqs) == [1, 2, 3]


async def test_failed_audit_leaves_no_status_change(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    with pytest.raises(ValueError, match="actor"):
        await transition(
            session, task, TaskStatus.PLANNED, reason=None, actor=Actor("system", "x" * 100), audit=AUDIT
        )
    await session.commit()  # a caller that swallows the error and commits anyway
    assert task.status == "draft" and task.version == 1
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.version, fresh.event_seq) == ("draft", 1, 0)


async def test_reason_is_redacted_everywhere(session: AsyncSession, task_id: uuid.UUID) -> None:
    secret = "Zk9-internal-sandbox-token-0123456789"
    audit = AuditWriter(Redactor([secret]))
    task = await load(session, task_id)
    await transition(
        session, task, TaskStatus.FAILED, reason=f"sandbox token {secret} rejected", actor=ACTOR, audit=audit
    )
    await session.commit()
    async with session.bind.connect() as conn:
        rows = [
            (
                await conn.execute(text("SELECT status_reason FROM tasks WHERE id = :id"), {"id": task_id})
            ).scalar(),
            (
                await conn.execute(
                    text("SELECT payload::text FROM task_events WHERE task_id = :id"), {"id": task_id}
                )
            ).scalar(),
            (
                await conn.execute(
                    text("SELECT metadata::text FROM audit_events WHERE resource_id = :id"),
                    {"id": str(task_id)},
                )
            ).scalar(),
        ]
    for row in rows:
        assert row is not None and secret not in row and "[REDACTED]" in row


async def test_long_reason_is_truncated_in_the_row_only(session: AsyncSession, task_id: uuid.UUID) -> None:
    S = TaskStatus
    task = await walk(session, task_id, S.PLANNED, S.QUEUED, S.RUNNING)
    await transition(session, task, S.FAILED, reason="E" * 300, actor=ACTOR, audit=AUDIT)
    await session.commit()
    fresh = await load(session, task_id)
    assert fresh.status == "failed" and fresh.status_reason == "E" * 200
    payload = await session.scalar(
        select(TaskEvent.payload).where(TaskEvent.task_id == task_id, TaskEvent.seq == 4)
    )
    assert payload is not None and payload["reason"] == "E" * 300


async def test_retry_after_failure_clears_completed_at(session: AsyncSession, task_id: uuid.UUID) -> None:
    S = TaskStatus
    task = await walk(session, task_id, S.PLANNED, S.QUEUED, S.RUNNING, S.FAILED)
    assert task.completed_at is not None
    task = await walk(session, task_id, S.QUEUED, S.RUNNING)
    assert task.completed_at is None and task.iteration == 1


async def test_retry_to_draft_clears_completed_at(session: AsyncSession, task_id: uuid.UUID) -> None:
    """ADR-076: a retry back to planning starts a run that has not finished; the iteration stays (#106)."""
    S = TaskStatus
    task = await walk(session, task_id, S.FAILED)
    assert task.completed_at is not None
    task = await walk(session, task_id, S.DRAFT)
    assert task.completed_at is None and task.iteration == 1
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.completed_at, fresh.iteration) == ("draft", None, 1)


EDGES = [(source, target) for source in TaskStatus for target in sorted(ALLOWED[source])]


@pytest.mark.parametrize(("source", "target"), EDGES, ids=[f"{s.value}->{t.value}" for s, t in EDGES])
async def test_the_pause_flag_lives_only_in_pausable(
    session: AsyncSession,
    project: tuple[uuid.UUID, uuid.UUID],  # noqa: F811 - the fixture of the transition matrix
    source: TaskStatus,
    target: TaskStatus,
) -> None:
    """P3: ``transition`` resets ``pause_requested`` on every edge into a status outside ``PAUSABLE``, in the
    row and in the local object, so a stale flag never pauses a later run unasked."""
    task = await task_in(session, project, source)
    # Set the way the pause API sets it: a plain UPDATE, without the version bump (R-F8).
    await session.execute(text("UPDATE tasks SET pause_requested = true WHERE id = :id"), {"id": task.id})
    await session.commit()
    await session.refresh(task)
    assert task.pause_requested is True
    await transition(session, task, target, reason=None, actor=ACTOR, audit=AUDIT)
    assert task.pause_requested is (target in PAUSABLE)
    await session.commit()
    stored = await session.scalar(text("SELECT pause_requested FROM tasks WHERE id = :id"), {"id": task.id})
    assert stored is (target in PAUSABLE)


async def test_invalid_transition_matches_the_refusal(session: AsyncSession, task_id: uuid.UUID) -> None:
    """The control writers raise ``invalid_transition`` before ``transition`` would: the same 409."""
    S = TaskStatus
    task = await walk(session, task_id, S.PLANNED, S.QUEUED)
    with pytest.raises(AppError) as caught:
        await transition(session, task, S.INTERRUPTED, reason=None, actor=ACTOR, audit=AUDIT)
    built = invalid_transition(S.QUEUED, S.INTERRUPTED)
    refused = caught.value
    assert (built.code, built.http_status, built.message, built.details, built.headers) == (
        refused.code,
        refused.http_status,
        refused.message,
        refused.details,
        refused.headers,
    )
    assert (built.code, built.http_status, built.message, built.details) == (
        "INVALID_TRANSITION",
        409,
        "A task cannot move from queued to interrupted",
        [{"from": "queued", "to": "interrupted"}],
    )


async def test_deleted_task_is_not_found(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    async with session.bind.begin() as conn:
        await conn.execute(text("DELETE FROM tasks WHERE id = :id"), {"id": task_id})
    with pytest.raises(AppError) as caught:
        await transition(session, task, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)
    assert (caught.value.code, caught.value.http_status) == ("NOT_FOUND", 404)


async def test_version_conflict_reports_current_state(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        stale = await load(session, task_id)
    async with sessions() as other:
        await walk(other, task_id, TaskStatus.PLANNED)
    async with sessions() as session:
        session.add(stale)
        with pytest.raises(AppError) as caught:
            await transition(session, stale, TaskStatus.CANCELLED, reason=None, actor=ACTOR, audit=AUDIT)
    assert caught.value.code == "VERSION_CONFLICT"
    assert caught.value.details == [{"current_status": "planned", "current_version": 2}]


async def test_locally_modified_status_is_refused(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    task.status = "completed"  # proves the refusal; tests/ is outside the status-writer scan
    with pytest.raises(ValueError, match="modified outside transition"):
        await transition(session, task, TaskStatus.QUEUED, reason=None, actor=ACTOR, audit=AUDIT)


async def test_task_must_belong_to_the_session(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    sessions = make_sessionmaker(engine)
    async with sessions() as owner, sessions() as other:
        task = await load(owner, task_id)
        with pytest.raises(ValueError, match="session"):
            await transition(other, task, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)


async def test_local_event_seq_is_refreshed(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await walk(session, task_id, TaskStatus.PLANNED, TaskStatus.QUEUED)
    assert task.event_seq == 2


async def test_database_rejects_status_writes_outside_transition(
    session: AsyncSession, engine: AsyncEngine, task_id: uuid.UUID
) -> None:
    async with engine.connect() as conn:
        with pytest.raises(DBAPIError, match=r"workflow\.states\.transition"):
            await conn.execute(text("UPDATE tasks SET status = 'completed' WHERE id = :id"), {"id": task_id})
    task = await load(session, task_id)
    async with engine.connect() as conn:
        with pytest.raises(DBAPIError, match="start as draft"):
            await conn.execute(
                text(
                    "INSERT INTO tasks (id, project_id, title, prompt, workflow_type, status, created_by) "
                    "VALUES (gen_random_uuid(), :p, 't', 'p', 'create', 'completed', :u)"
                ),
                {"p": task.project_id, "u": task.created_by},
            )


async def test_aba_stale_version_conflicts(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    """Same status, older version: only the version predicate can catch it (backend review WP-1.1e)."""
    S = TaskStatus
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        await walk(session, task_id, S.PLANNED, S.QUEUED, S.RUNNING, S.FAILED)
        stale = await load(session, task_id)
    async with sessions() as other:
        await walk(other, task_id, S.QUEUED, S.RUNNING, S.FAILED)  # back to "failed", newer version
    async with sessions() as session:
        session.add(stale)
        with pytest.raises(AppError) as caught:
            await transition(session, stale, S.QUEUED, reason=None, actor=ACTOR, audit=AUDIT)
    assert caught.value.code == "VERSION_CONFLICT"


async def test_cancelling_a_failed_task_keeps_its_finish_time(
    session: AsyncSession, task_id: uuid.UUID
) -> None:
    S = TaskStatus
    task = await walk(session, task_id, S.PLANNED, S.QUEUED, S.RUNNING, S.FAILED)
    finished = task.completed_at
    task = await walk(session, task_id, S.CANCELLED)
    assert task.completed_at == finished


async def test_status_change_reaches_a_subscriber(session: AsyncSession, task_id: uuid.UUID) -> None:
    from redis.asyncio import Redis

    from app.core.events import RedisEventBus, commit_and_publish, task_channel
    from tests.conftest import make_test_env

    redis = Redis.from_url(make_test_env()["REDIS_URL"])
    pubsub = redis.pubsub()
    try:
        await pubsub.subscribe(task_channel(task_id))
        await pubsub.get_message(timeout=1)
        task = await load(session, task_id)
        await transition(session, task, TaskStatus.PLANNED, reason="ready", actor=ACTOR, audit=AUDIT)
        await commit_and_publish(session, RedisEventBus(redis))
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=2)
    finally:
        await pubsub.aclose()
        await redis.aclose()
    assert message is not None
    assert '"task.status_changed"' in message["data"].decode() and '"planned"' in message["data"].decode()


async def test_rolled_back_transition_leaves_nothing(session: AsyncSession, task_id: uuid.UUID) -> None:
    from app.core.events import publish_pending

    class Recorder:
        def __init__(self) -> None:
            self.sent: list[Any] = []

        async def publish(self, channel: str, message: dict[str, Any]) -> None:
            self.sent.append(message)

    task = await load(session, task_id)
    await transition(session, task, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)
    await session.rollback()
    bus = Recorder()
    await publish_pending(session, bus)
    assert bus.sent == []
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.event_seq) == ("draft", 0)


async def test_expired_task_object_is_refused_clearly(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    session.expire(task)
    with pytest.raises(ValueError, match="reload"):
        await transition(session, task, TaskStatus.PLANNED, reason=None, actor=ACTOR, audit=AUDIT)


async def test_fail_task_writes_code_and_status(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    await fail_task(session, task, error_code="step_failed", message="boom", actor=ACTOR, audit=AUDIT)
    await session.commit()
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.error_code, fresh.error_message) == ("failed", "step_failed", "boom")
    assert fresh.status_reason == "step_failed"
    event = await session.scalar(select(TaskEvent).where(TaskEvent.task_id == task_id))
    assert event is not None and event.type == "task.status_changed"
    assert event.payload == {"from": "draft", "to": "failed", "reason": "step_failed"}
    audit = await session.scalar(
        select(AuditEvent).where(
            AuditEvent.action == "task.status_changed", AuditEvent.resource_id == str(task_id)
        )
    )
    assert audit is not None and audit.metadata_["to"] == "failed"


async def test_fail_task_redacts_and_truncates_message(session: AsyncSession, task_id: uuid.UUID) -> None:
    audit = AuditWriter(Redactor(["s3cr3t-literal-value"]))
    task = await load(session, task_id)
    message = "token s3cr3t-literal-value " + "x" * 2000
    await fail_task(session, task, error_code="e", message=message, actor=ACTOR, audit=audit)
    await session.commit()
    fresh = await load(session, task_id)
    assert fresh.error_message is not None
    assert "s3cr3t-literal-value" not in fresh.error_message
    assert len(fresh.error_message) == 1000


@pytest.mark.parametrize(
    "code",
    ["E" * 65, "a" * 65, "STEP_FAILED", "1_step", "has space", "sk-" + "test-secret-0123", "", "_lead"],
)
async def test_fail_task_rejects_a_malformed_code(
    session: AsyncSession, task_id: uuid.UUID, code: str
) -> None:
    task = await load(session, task_id)
    with pytest.raises(ValueError, match="error_code") as raised:
        await fail_task(session, task, error_code=code, message="m", actor=ACTOR, audit=AUDIT)
    assert code not in str(raised.value) or code == ""  # the value is not echoed back
    assert (await load(session, task_id)).status == "draft"


async def test_fail_task_accepts_a_snake_case_code(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    await fail_task(session, task, error_code="planning_interrupted", message="m", actor=ACTOR, audit=AUDIT)
    assert task.error_code == "planning_interrupted"
    task = await load(session, task_id)
    assert (task.status, task.error_code) == ("failed", "planning_interrupted")


async def test_fail_task_rolls_back_together(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        stale = await load(session, task_id)
    async with sessions() as other:
        await walk(other, task_id, TaskStatus.PLANNED)
    async with sessions() as session:
        session.add(stale)
        with pytest.raises(AppError) as caught:
            await fail_task(session, stale, error_code="e", message="m", actor=ACTOR, audit=AUDIT)
        assert caught.value.code == "VERSION_CONFLICT"
        # Same transaction, no rollback: the savepoint alone must have undone the error columns.
        assert await session.scalar(select(Task.error_code).where(Task.id == task_id)) is None
        assert stale.error_code is None and stale.error_message is None
        assert not inspect(stale).expired_attributes
        await session.refresh(stale)
        assert (stale.status, stale.version) == ("planned", 2)
        await session.rollback()


async def test_fail_task_refuses_expired_task(session: AsyncSession, task_id: uuid.UUID) -> None:
    task = await load(session, task_id)
    session.expire(task)
    with pytest.raises(ValueError, match="reload"):
        await fail_task(session, task, error_code="e", message="m", actor=ACTOR, audit=AUDIT)
    await session.rollback()
    fresh = await load(session, task_id)
    assert (fresh.status, fresh.error_code, fresh.error_message, fresh.version) == ("draft", None, None, 1)
