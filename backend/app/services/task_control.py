"""Cancel, pause and resume a task from the API (WP-3.2f1 spec §16.7.2 #110, R-F1, R-F2, R-F7, R-F10;
WP-3.2f2 #108, #109, P11, P15, P21, L4). Framework-free.

Pause and resume follow the same shape: authorize, the control writer under the row lock, commit, then the
view is re-read in a new session (the writer leaves the loaded row partly stale). Pause is not gated by the
engine and ignores the project status. Resume is gated first (503), needs an active project, and after the
commit hands the task to the dispatcher within ``ENQUEUE_TIMEOUT_S``: the answer says ``sent`` or
``deferred``.

Order: authorize (``task:control``), ``request_cancel`` under the row lock, commit, and only then kill the
task's sandbox runs, outside any DB session and inside ``KILL_TIMEOUT_S``. A kill that fails or hangs never
reaches the caller and never moves the status: it is marked instead (a ``task.log`` event and a
``task.cancel_unconfirmed`` audit, one short transaction) so the user and an auditor can see it. The caller
learns what the kill did (``CancelResult.kill``, R9) even when that marker could not be written.

Each record written after the commit is bounded by ``RECORD_TIMEOUT_S``. A record that fails or times out is
logged at error level and dropped: the committed cancel stands.

Logs and the marker carry the error class only: never its message, which may hold manager output.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import partial
from typing import Final, Literal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.audit import AuditWriter
from app.core.db import bound_transaction
from app.core.events import emit_task_event
from app.core.logging import get_logger
from app.models.tasks import Task
from app.sandbox.client import SandboxClient
from app.services.projects import Actor, authorize, not_found
from app.services.tasks import TaskView, ensure_engine_available, require_active, task_view
from app.workflow.control import request_cancel, request_pause, request_resume
from app.workflow.dispatch import Dispatcher
from app.workflow.states import Actor as WorkflowActor

logger = get_logger(__name__)

KILL_TIMEOUT_S: Final = 10.0
ENQUEUE_TIMEOUT_S: Final = 10.0  # the service does not trust the adapter's own send timeout (P21)
RECORD_TIMEOUT_S: Final = 5.0  # each post-commit record write: the run_killed audit, the unconfirmed marker
CANCEL_UNCONFIRMED_MESSAGE: Final = "The sandbox could not confirm that the task's processes were stopped."

# What the kill of the task's sandbox runs did (R9): none was needed, it returned, or it raised or timed out
# (whether or not the unconfirmed marker was then written).
KillState = Literal["not_needed", "confirmed", "unconfirmed"]

# What resume did with the task after the commit: handed to the dispatcher, or left for the sweep.
DispatchState = Literal["sent", "deferred"]


@dataclass(frozen=True)
class TaskControlEnv:
    sessions: async_sessionmaker[AsyncSession]
    audit: AuditWriter
    sandbox: SandboxClient
    dispatcher: Dispatcher | None = None


@dataclass(frozen=True)
class CancelResult:
    view: TaskView
    kill: KillState


@dataclass(frozen=True)
class ResumeResult:
    view: TaskView
    dispatch: DispatchState


@dataclass(frozen=True)
class _Subject:
    """Who cancelled which task: what every post-commit record names (ids and the caller's ip only)."""

    actor: WorkflowActor
    ip: str | None
    task_id: uuid.UUID
    project_id: uuid.UUID

    @property
    def correlation_id(self) -> str:
        return f"task:{self.task_id}"


async def _kill(env: TaskControlEnv, subject: _Subject) -> KillState:
    """Kill the task's runs with no session open; never raises (a failure is marked, R-F10).

    The cancel is already committed here, so any ``Exception`` from the kill is an unconfirmed kill and any
    from the records is logged and dropped. ``CancelledError`` is not an ``Exception`` and still propagates.
    """
    try:
        async with asyncio.timeout(KILL_TIMEOUT_S):
            killed = await env.sandbox.kill_task(subject.task_id)
    except Exception as exc:
        kill_error_type = type(exc).__name__
        await _record(
            "cancel_unconfirmed",
            subject,
            partial(_mark_unconfirmed, env, subject, kill_error_type),
            kill_error_type=kill_error_type,
        )
        return "unconfirmed"
    if killed > 0:
        await _record("run_killed", subject, partial(_audit_killed, env, subject, killed))
    return "confirmed"


async def _record(
    record: str,
    subject: _Subject,
    write: Callable[[], Awaitable[None]],
    *,
    kill_error_type: str | None = None,
) -> None:
    """One post-commit record within ``RECORD_TIMEOUT_S``. A failure, a timeout included (``TimeoutError``),
    is logged at error level by type and dropped; a lost marker also names the kill's error type."""
    try:
        async with asyncio.timeout(RECORD_TIMEOUT_S):
            await write()
    except Exception as exc:
        kill = {} if kill_error_type is None else {"kill_error_type": kill_error_type}
        logger.error(
            "task_cancel_record_failed",
            task_id=str(subject.task_id),
            record=record,
            error_type=type(exc).__name__,
            **kill,
        )


async def _audit_killed(env: TaskControlEnv, subject: _Subject, killed: int) -> None:
    async with env.sessions() as session:
        await bound_transaction(session)
        await env.audit.write(
            session,
            actor_type=subject.actor.type,
            actor_id=subject.actor.id,
            action="sandbox.run_killed",
            result="success",
            resource_type="task",
            resource_id=str(subject.task_id),
            project_id=subject.project_id,
            metadata={"killed": killed},
            correlation_id=subject.correlation_id,
            ip=subject.ip,
        )
        await session.commit()


async def _mark_unconfirmed(env: TaskControlEnv, subject: _Subject, error_type: str) -> None:
    """The ``task.log`` event and the ``task.cancel_unconfirmed`` audit, in one transaction (R-F10)."""
    async with env.sessions() as session:
        await bound_transaction(session)
        await emit_task_event(
            session,
            None,
            subject.task_id,
            "task.log",
            {"level": "warning", "code": "cancel_unconfirmed", "message": CANCEL_UNCONFIRMED_MESSAGE},
            redactor=env.audit.redactor,
        )
        await env.audit.write(
            session,
            actor_type=subject.actor.type,
            actor_id=subject.actor.id,
            action="task.cancel_unconfirmed",
            result="error",
            resource_type="task",
            resource_id=str(subject.task_id),
            project_id=subject.project_id,
            metadata={"error_type": error_type},
            correlation_id=subject.correlation_id,
            ip=subject.ip,
        )
        await session.commit()
    logger.warning("task_cancel_unconfirmed", task_id=str(subject.task_id), error_type=error_type)


async def cancel_task(
    env: TaskControlEnv,
    actor: Actor,
    task_id: uuid.UUID,
    *,
    reason: str | None,
    iteration_max: int,
) -> CancelResult:
    """Cancel ``task_id``: 404 missing or out of scope, 403 without ``task:control``, 409 when finished or
    when the row stays locked (busy). The result carries what the kill did (R9)."""
    workflow_actor = WorkflowActor("user", str(actor.user_id))
    async with env.sessions() as session:
        task = await session.get(Task, task_id)
        if task is None:
            raise not_found()
        project_id = task.project_id
        await authorize(session, actor, project_id, "task:control")
        try:
            decision = await request_cancel(
                session, task_id, actor=workflow_actor, audit=env.audit, reason=reason, ip=actor.ip
            )
        except LookupError:
            raise not_found() from None  # deleted between the load and the lock
        await session.commit()
    kill: KillState = "not_needed"
    if decision.kill:
        kill = await _kill(env, _Subject(workflow_actor, actor.ip, task_id, project_id))
    return CancelResult(await _fresh_view(env, actor, task_id, iteration_max=iteration_max), kill)


async def _fresh_view(
    env: TaskControlEnv, actor: Actor, task_id: uuid.UUID, *, iteration_max: int
) -> TaskView:
    """The task as the database holds it now: a new session, the row reloaded (``populate_existing``)."""
    async with env.sessions() as session:
        fresh = await session.get(Task, task_id, populate_existing=True)
        if fresh is None:
            raise not_found()
        return await task_view(session, fresh, iteration_max=iteration_max, actor=actor)


async def pause_task(
    env: TaskControlEnv, actor: Actor, task_id: uuid.UUID, *, iteration_max: int
) -> TaskView:
    """Ask ``task_id`` to pause (404 missing or out of scope, 403 without ``task:control``, 409 not pausable
    or busy). Not gated by the engine and independent of the project status."""
    workflow_actor = WorkflowActor("user", str(actor.user_id))
    async with env.sessions() as session:
        task = await session.get(Task, task_id)
        if task is None:
            raise not_found()
        await authorize(session, actor, task.project_id, "task:control")
        try:
            outcome = await request_pause(
                session, task_id, actor=workflow_actor, audit=env.audit, ip=actor.ip
            )
        except LookupError:
            raise not_found() from None  # deleted between the load and the lock
        await session.commit()
    logger.info("task_pause_requested", task_id=str(task_id), outcome=outcome)
    return await _fresh_view(env, actor, task_id, iteration_max=iteration_max)


async def resume_task(
    env: TaskControlEnv, actor: Actor, task_id: uuid.UUID, *, iteration_max: int
) -> ResumeResult:
    """Resume ``task_id``: 503 while the engine is gated (before anything else), 404, 403, 409 (project not
    active, not resumable, busy). The status is committed before the task is handed to the dispatcher."""
    ensure_engine_available()
    workflow_actor = WorkflowActor("user", str(actor.user_id))
    async with env.sessions() as session:
        task = await session.get(Task, task_id)
        if task is None:
            raise not_found()
        project, _ = await authorize(session, actor, task.project_id, "task:control", lock=False)
        require_active(project)
        try:
            decision = await request_resume(
                session, task_id, actor=workflow_actor, audit=env.audit, ip=actor.ip
            )
        except LookupError:
            raise not_found() from None  # deleted between the load and the lock
        await session.commit()
    logger.info(
        "task_resumed", task_id=str(task_id), **{"from": str(decision.source)}, to=str(decision.target)
    )
    dispatch = await _enqueue(env, task_id)
    logger.info("task_resume_dispatched", task_id=str(task_id), dispatch=dispatch)
    return ResumeResult(await _fresh_view(env, actor, task_id, iteration_max=iteration_max), dispatch)


async def _enqueue(env: TaskControlEnv, task_id: uuid.UUID) -> DispatchState:
    """Hand the resumed task to the dispatcher within ``ENQUEUE_TIMEOUT_S``; never raises but for a cancel.

    The status is already committed (#109, P11): a failed, hung or missing enqueue leaves a ``queued`` task
    that the dispatch sweep sends again once ``DISPATCH_GRACE_S`` has passed since ``dispatch.at``. Both
    ``except`` clauses sit outside the timeout block so a timeout is a failure, never a cancellation.
    """
    if env.dispatcher is None:
        logger.warning("resume_enqueue_skipped", task_id=str(task_id))
        return "deferred"
    try:
        async with asyncio.timeout(ENQUEUE_TIMEOUT_S):
            await env.dispatcher.enqueue_task(task_id)
    except asyncio.CancelledError:
        logger.warning("resume_enqueue_cancelled", task_id=str(task_id))
        raise
    except Exception as exc:
        logger.error("resume_enqueue_failed", task_id=str(task_id), error_type=type(exc).__name__)
        return "deferred"
    return "sent"
