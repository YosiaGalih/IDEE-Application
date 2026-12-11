"""Task control requests from the API (WP-3.2f1 cancel, WP-3.2f2 pause and resume): the API's status writers.

Every request runs under one ``SELECT ... FOR UPDATE`` of the task row in the caller's transaction
(``_lock``): nothing here commits, and the caller kills the sandbox processes or enqueues the run after its
commit.

- **Cancel** (spec §16.7.2 #101, #111, #112, R-F8) is a hybrid writer of ``cancelled``: the flag always, and
  the transition itself only when no live lease holds the task. With a live lease the engine reads the flag
  and writes ``cancelled`` (spec §16.7.1); recovery does it for an expired lease.
- **Pause** (spec §16.7.5 E, P2, P8, P9) follows the same shape for ``interrupted paused_by_user``: a flag
  under a live lease, read by the engine at its next step boundary, and the transition itself (with the lease
  emptied, R-G5) when no live lease holds the run. There is no kill (#103).
- **Resume** (P4, P10, R-G1, R-G4, R-W2) moves ``interrupted`` to ``queued`` and retries ``failed`` to
  ``queued`` or, after a failed planning, to ``draft`` (``retry_target``).

Control audits (R-W1): written unless the flag was already set and the lease is still live; a refusal writes
nothing (no audit, no event, no row change).
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from typing import Any, Final, Literal

from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import set_committed_value

from app.core.audit import AuditWriter
from app.core.db import bound_transaction
from app.core.errors import AppError
from app.core.logging import get_logger
from app.models.tasks import Task, TaskEvent
from app.workflow import engine as engine_module
from app.workflow.checkpoint import drop_completed_steps, stamp_dispatch
from app.workflow.lease import clear_lease
from app.workflow.states import (
    ALLOWED,
    CANCEL_REASON,
    PAUSABLE,
    PAUSE_REASON,
    RESUMABLE,
    RESUME_REASON,
    VALIDATION_UNAVAILABLE,
    TaskStatus,
    invalid_transition,
    transition,
)
from app.workflow.states import Actor as WorkflowActor

logger = get_logger(__name__)

REASON: Final = CANCEL_REASON  # the engine's and recovery's too (#105): one definition, in states
REASON_MAX_LENGTH: Final = 200
# The checkpoint keys a retry to ``draft`` drops with the planning steps (R-G2, R-W3): no plan, approval
# mark or question from the failed attempt stays visible to the next one.
REPLAN_DROPPED_KEYS: Final = ("plan", "plan_approved", "clarification_questions")
_LOCK_NOT_AVAILABLE: Final = "55P03"  # lock_not_available: the row stayed locked past lock_timeout
_RUNNING = frozenset({TaskStatus.RUNNING.value, TaskStatus.VALIDATING.value})
_STATUS_CHANGED: Final = "task.status_changed"  # read only: the event ``transition`` writes


def _predecessors(target: TaskStatus) -> frozenset[str]:
    """The statuses with an ``ALLOWED`` edge into ``target``."""
    return frozenset(source.value for source, targets in ALLOWED.items() if target in targets)


# R-RB1: the phases a retry route can name. A status outside them cannot have produced the history.
_BEFORE_FAILED: Final = _predecessors(TaskStatus.FAILED)
_BEFORE_APPROVAL: Final = _predecessors(TaskStatus.WAITING_APPROVAL)

# What ``request_pause`` did: set the flag for the live engine, wrote ``interrupted`` itself, or nothing.
PauseOutcome = Literal["flagged", "paused", "noop"]


@dataclass(frozen=True)
class CancelDecision:
    status_before: str
    cancelled_now: bool
    kill: bool
    noop: bool


@dataclass(frozen=True)
class ResumeDecision:
    source: TaskStatus
    target: TaskStatus


def _busy() -> AppError:
    """The task row stayed locked past ``lock_timeout`` (R11): 409, and ``Retry-After`` frees the key."""
    return AppError(
        "CONFLICT",
        "The task is busy; retry",
        http_status=409,
        details=[{"reason": "busy"}],
        headers={"Retry-After": "1"},
    )


def _conflict(reason: str, message: str) -> AppError:
    """409 ``CONFLICT`` with ``[{"reason": reason}]``.

    The same shape as ``_conflict`` in ``app/services/tasks.py``, kept here because the workflow layer never
    imports services (F11).
    """
    return AppError("CONFLICT", message, http_status=409, details=[{"reason": reason}])


async def _lock(session: AsyncSession, task_id: uuid.UUID) -> tuple[Task, bool]:
    """Lock the task row, reload it, and say whether a live lease holds it (by the DB clock).

    Raises ``_busy()`` when the row stays locked past ``lock_timeout`` and ``LookupError`` when the task does
    not exist.
    """
    await bound_transaction(session)
    try:
        locked = (
            await session.execute(select(Task.id).where(Task.id == task_id).with_for_update())
        ).one_or_none()
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) == _LOCK_NOT_AVAILABLE:
            raise _busy() from None
        raise
    if locked is None:
        raise LookupError("task not found")
    # Reloaded after the lock so the object, the flags and the lease are what the lock protects.
    task = (
        await session.execute(
            select(Task).where(Task.id == task_id).execution_options(populate_existing=True)
        )
    ).scalar_one()
    live = bool(
        await session.scalar(
            select(
                (Task.lease_owner.is_not(None))
                & (Task.lease_expires_at.is_not(None))
                & (Task.lease_expires_at > func.clock_timestamp())
            ).where(Task.id == task_id)
        )
    )
    return task, live


async def _audit_control(
    session: AsyncSession,
    task: Task,
    action: str,
    *,
    actor: WorkflowActor,
    audit: AuditWriter,
    ip: str | None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """One control audit (AG-13 L4): the caller's ip and ``task:<id>`` as correlation id, always."""
    await audit.write(
        session,
        actor_type=actor.type,
        actor_id=actor.id,
        action=action,
        result="success",
        resource_type="task",
        resource_id=str(task.id),
        project_id=task.project_id,
        metadata=metadata,
        correlation_id=f"task:{task.id}",
        ip=ip,
    )


async def flag_cancel_requested(session: AsyncSession, task_ids: Collection[uuid.UUID]) -> None:
    """Set ``cancel_requested`` on ``task_ids`` in one Core UPDATE, in the caller's transaction (R-F8).

    No status and no version bump: the engine's version-checked writes stay valid, and a live engine sees
    the flag at its next boundary. ``synchronize_session=False`` leaves a loaded ``Task.cancel_requested``
    stale: callers decide from what they read before this call, or re-select.
    """
    await session.execute(
        update(Task)
        .where(Task.id.in_(list(task_ids)))
        .values(cancel_requested=True)
        .execution_options(synchronize_session=False)
    )


async def flag_pause_requested(session: AsyncSession, task_id: uuid.UUID) -> None:
    """Set ``pause_requested`` on ``task_id`` in one Core UPDATE, in the caller's transaction (R-F8 pattern).

    No version bump; a loaded ``Task.pause_requested`` is stale after it. Only ``transition`` clears the flag,
    for a target outside ``PAUSABLE`` (P3).
    """
    await session.execute(
        update(Task)
        .where(Task.id == task_id)
        .values(pause_requested=True)
        .execution_options(synchronize_session=False)
    )


async def request_cancel(
    session: AsyncSession,
    task_id: uuid.UUID,
    *,
    actor: WorkflowActor,
    audit: AuditWriter,
    reason: str | None,
    ip: str | None,
) -> CancelDecision:
    """Ask for ``task_id`` to be cancelled under the row lock; the caller commits, then kills and publishes.

    Raises ``AppError("INVALID_TRANSITION")`` (409) for a ``completed`` or ``rejected`` task, ``_busy()``
    (409) when the row stays locked past ``lock_timeout``, and ``LookupError`` when the task does not exist.
    ``ip`` is the caller's, recorded with the audit (D3: required, so no caller forgets it).
    """
    task, live = await _lock(session, task_id)
    source = TaskStatus(task.status)
    kill = live or source.value in _RUNNING
    if source is TaskStatus.CANCELLED:
        return CancelDecision(source.value, cancelled_now=False, kill=False, noop=True)
    if TaskStatus.CANCELLED not in ALLOWED[source]:
        raise invalid_transition(source, TaskStatus.CANCELLED)
    already_flagged = task.cancel_requested  # read before the Core UPDATE; the object is stale after it
    if not already_flagged:
        # task.cancel_requested is stale after this: callers use CancelDecision, not the ORM attribute.
        await flag_cancel_requested(session, [task_id])
    # R-W1: a repeat under a live lease writes no second audit (the flag was audited by the first call), but
    # the lease may have died since; the transition below is then this call's own act and is audited.
    if not already_flagged or not live:
        metadata: dict[str, Any] = {}
        if reason:
            metadata["reason"] = audit.redactor.redact(reason)[:REASON_MAX_LENGTH]
        await _audit_control(
            session, task, "task.cancel_requested", actor=actor, audit=audit, ip=ip, metadata=metadata or None
        )
    if live:
        return CancelDecision(source.value, cancelled_now=False, kill=kill, noop=False)
    await transition(session, task, TaskStatus.CANCELLED, reason=REASON, actor=actor, audit=audit)
    return CancelDecision(source.value, cancelled_now=True, kill=kill, noop=False)


async def request_pause(
    session: AsyncSession,
    task_id: uuid.UUID,
    *,
    actor: WorkflowActor,
    audit: AuditWriter,
    ip: str | None,
) -> PauseOutcome:
    """Ask for ``task_id`` to pause under the row lock; the caller commits.

    ``"noop"`` for a task already paused (P9), ``"flagged"`` under a live lease (the engine stops at its next
    step boundary), ``"paused"`` when no live lease holds the run and this call wrote ``interrupted`` itself
    (P2) and logged ``task_paused`` with the lease it found. Raises ``INVALID_TRANSITION`` (409) outside
    ``PAUSABLE``, ``CONFLICT`` ``cancel_requested`` (409) when a cancel was asked for (P8), ``_busy()`` and
    ``LookupError`` as ``_lock`` does. The loaded task is partly stale afterwards (Core UPDATEs): its
    ``pause_requested`` after ``"flagged"``, its ``lease_owner`` and ``lease_expires_at`` after ``"paused"``;
    re-select it.
    """
    task, live = await _lock(session, task_id)
    source = TaskStatus(task.status)
    if source is TaskStatus.INTERRUPTED and task.status_reason == PAUSE_REASON:
        return "noop"
    if source not in PAUSABLE:
        raise invalid_transition(source, TaskStatus.INTERRUPTED)
    if task.cancel_requested:
        raise _conflict(CANCEL_REASON, "A cancel was requested for this task")
    already = task.pause_requested  # read before the Core UPDATE; the object is stale after it
    if not already or not live:  # R-W1, as in request_cancel
        await _audit_control(session, task, "task.pause_requested", actor=actor, audit=audit, ip=ip)
    if live:
        if not already:
            await flag_pause_requested(session, task_id)
        return "flagged"
    # Read before clear_lease empties it: the trail of a dead holder, as recovery's task_recovered keeps.
    expired = task.lease_expires_at
    await transition(session, task, TaskStatus.INTERRUPTED, reason=PAUSE_REASON, actor=actor, audit=audit)
    await clear_lease(session, task_id)  # R-G5: as recovery does; the dead holder never renews again
    logger.info(
        "task_paused",
        task_id=str(task_id),
        actor=actor.type,
        lease_expired_at=None if expired is None else expired.isoformat(),
    )
    return "paused"


def _completed_steps(task: Task) -> list[str]:
    """``checkpoint.completed_steps``: ``[]`` when the key is missing; a 409 for an unreadable checkpoint.

    A value that is present but malformed (an object, a string, ``null``, a non-str item), or a checkpoint
    that is not an object, is refused before any write (R-W2, I-8): the run cannot tell which steps are done.
    So is a ``dispatch`` that is present but not an object: ``stamp_dispatch`` would make it an array the
    sweep never finds, and a ``deferred`` resume would never run.
    """
    checkpoint: Any = task.checkpoint
    steps = checkpoint.get("completed_steps", []) if isinstance(checkpoint, dict) else None
    dispatch = checkpoint.get("dispatch", {}) if isinstance(checkpoint, dict) else None
    if (
        not isinstance(steps, list)
        or not all(isinstance(step, str) for step in steps)
        or not isinstance(dispatch, dict)
    ):
        logger.error("resume_checkpoint_invalid", task_id=str(task.id))
        raise _conflict("checkpoint_invalid", "The task's checkpoint is not readable; it cannot be resumed")
    return steps


async def retry_target(session: AsyncSession, task: Task) -> TaskStatus:
    """Where a ``failed`` task restarts (P4, N78): ``draft`` when it failed while planning, else ``queued``.

    Read from the two newest ``task.status_changed`` events of this task (other event types never count). A
    failure out of an approval wait looks one event further back, to the phase that asked for the approval.
    Any ambiguity fails closed (F12): 409 ``retry_route_unknown`` with an error log naming the cause. A phase
    that ``ALLOWED`` gives no edge into the status the history says came next (``failed``, or
    ``waiting_approval`` on the approval route) is ``phase_invalid`` too (R-RB1): only a forged history
    holds one. The checkpoint's ``plan_approved`` is not read yet (P5).
    """
    rows = (
        await session.scalars(
            select(TaskEvent.payload)
            .where(TaskEvent.task_id == task.id, TaskEvent.type == _STATUS_CHANGED)
            .order_by(TaskEvent.seq.desc())
            .limit(2)
        )
    ).all()
    payloads: list[Any] = [*rows, {}, {}]
    newest, before = (payload if isinstance(payload, dict) else {} for payload in payloads[:2])
    cause: str | None = None
    phase: Any = newest.get("from")
    predecessors = _BEFORE_FAILED
    if newest.get("to") != TaskStatus.FAILED.value:
        cause = "last_not_failed"
    elif phase == TaskStatus.WAITING_APPROVAL.value:
        if before.get("to") != TaskStatus.WAITING_APPROVAL.value:
            cause = "approval_entry_missing"
        phase, predecessors = before.get("from"), _BEFORE_APPROVAL
    # Not a status, or a status with no edge into the next event's status (R-RB1: an impossible predecessor).
    if cause is None and (not isinstance(phase, str) or phase not in predecessors):
        cause = "phase_invalid"
    if cause is not None:
        logger.error("retry_route_unknown", task_id=str(task.id), cause=cause)
        raise _conflict("retry_route_unknown", "Where this task should restart is not known")
    return TaskStatus.DRAFT if phase == TaskStatus.DRAFT.value else TaskStatus.QUEUED


async def request_resume(
    session: AsyncSession,
    task_id: uuid.UUID,
    *,
    actor: WorkflowActor,
    audit: AuditWriter,
    ip: str | None,
) -> ResumeDecision:
    """Resume ``interrupted`` or retry ``failed`` under the row lock; the caller commits, then enqueues.

    Every check reads before the first write, so a refusal writes nothing. Raises ``INVALID_TRANSITION``
    (409) outside ``RESUMABLE`` (P10), ``CONFLICT`` (409) ``validation_unavailable``, ``cancel_requested``,
    ``checkpoint_invalid``, ``retry_route_unknown`` or ``no_remaining_step`` (R-G1), and ``_busy()`` and
    ``LookupError`` as ``_lock`` does. The loaded task's ``checkpoint`` is stale afterwards: re-select it.
    """
    task, _ = await _lock(session, task_id)
    source = TaskStatus(task.status)
    if source not in RESUMABLE:
        raise invalid_transition(source, TaskStatus.QUEUED)
    if source is TaskStatus.INTERRUPTED and task.status_reason == VALIDATION_UNAVAILABLE:
        raise _conflict(VALIDATION_UNAVAILABLE, "The task waits for validation, which is not available yet")
    if task.cancel_requested:  # defensive: every flagged task ends cancelled (#101, #105)
        raise _conflict(CANCEL_REASON, "A cancel was requested for this task")
    completed = _completed_steps(task)  # both routes (R-W2): the retry to draft reads it too
    target = TaskStatus.QUEUED if source is TaskStatus.INTERRUPTED else await retry_target(session, task)
    # Read through the module so a test that patches the pipeline is what this check sees.
    if target is TaskStatus.QUEUED and all(step in completed for step in engine_module.PIPELINE["running"]):
        raise _conflict("no_remaining_step", "The task has no step left to run")
    replan = target is TaskStatus.DRAFT
    # One savepoint: the error columns, the checkpoint, the status and the audit change together, or none.
    async with session.begin_nested():
        await session.execute(
            update(Task)
            .where(Task.id == task_id)
            .values(error_code=None, error_message=None)
            .execution_options(synchronize_session=False)
        )
        if replan:
            planning = engine_module.PIPELINE["draft"]
            await drop_completed_steps(session, task_id, planning, keys=REPLAN_DROPPED_KEYS)
        await stamp_dispatch(session, task_id, reset_planning=replan)
        await transition(session, task, target, reason=RESUME_REASON, actor=actor, audit=audit)
        await _audit_control(
            session,
            task,
            "task.resume_requested",
            actor=actor,
            audit=audit,
            ip=ip,
            metadata={"from": source.value, "to": target.value},
        )
    set_committed_value(task, "error_code", None)
    set_committed_value(task, "error_message", None)
    return ResumeDecision(source, target)
