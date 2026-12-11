"""Task engine (spec WP-3.2 §14 #40, §14.4a): runs a task's registered steps; it calls no LLM itself.

One delivery:
- claims a ``draft`` or ``queued`` task and, in the claim transaction, moves ``queued`` to ``running`` or
  counts a planning attempt (the fourth fails the task with ``planning_interrupted``);
- runs, in order, each step of ``PIPELINE[status]`` that is not in ``checkpoint.completed_steps``, while a
  background heartbeat renews the lease.

After the claim, each write around a step is a short transaction that first renews the lease and re-reads the
status, so no session is open while a step runs, nothing is written once the lease is lost (``LeaseLost``: the
recovery sweep owns the task), and a status changed from outside only releases the lease.

The same locked read takes the stop requests, the cancel first (spec §16.7.2 #105, §16.7.5 C):
- a set cancel flag writes ``cancelled`` at every write around a step and drops a step's result;
- a set pause flag writes ``interrupted paused_by_user`` only at a step boundary of a ``PAUSABLE`` status:
  before a step starts, when the delivery limit stops the run between steps (P13), and at the release of a
  delivery that ends without a write of its own (exhausted pipeline, abandoned step). A step's own result is
  never dropped for a pause: a done step is recorded (R-T3g) and the pause lands at the next boundary.
The heartbeat fires a step's cancel token for a cancel only, never for a pause (#103).
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Literal, NamedTuple, NoReturn

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.audit import AuditWriter
from app.core.cancel import CancelToken
from app.core.db import bound_transaction
from app.core.events import EventBus, commit_and_publish, emit_task_event
from app.core.logging import get_logger
from app.models.tasks import Task
from app.workflow.checkpoint import add_completed_step, count_planning_attempt
from app.workflow.lease import (
    HEARTBEAT_SECONDS,
    LEASE_SAFETY_SECONDS,
    ClaimResult,
    LeaseGuard,
    LeaseLost,
    claim_lease,
    lease_duration,
    release_lease,
    renew_lease,
    renew_lease_flags,
    revoke_lease_owner,
)
from app.workflow.states import (
    CANCEL_REASON,
    PAUSABLE,
    PAUSE_REASON,
    Actor,
    TaskStatus,
    check_error_code,
    fail_task,
    transition,
)
from app.workflow.states import VALIDATION_UNAVAILABLE as VALIDATION_UNAVAILABLE

# LeaseLost and TaskStatus are also what a step takes from this module (spec §16.6.6 R-D3): the step packages
# never import app.workflow.lease or app.workflow.states (import-linter contract); a test pins the identity.
# So is VALIDATION_UNAVAILABLE, the reason a step interrupts a run with while validation is missing (3.2e).
# CANCEL_REASON, the reason of every cancelled write (the API's and recovery's too, #105), and PAUSE_REASON,
# that of every paused write (the API's and recovery's too), come from states: one definition each (D4).
ACTOR = Actor("system", "engine")
MAX_PLANNING_ATTEMPTS = 3
# Spec §16.4 #76: a wall-clock bound on every engine transaction, over the server-side lock and statement
# timeouts (a black-holed connection never answers either). Read at call time.
ENGINE_WRITE_TIMEOUT_S = 15
# AG-13 C1: how long a step may keep cleaning up after the delivery-limit cancel. Past it the heartbeat stops,
# the lease lapses and recovery takes the task. Margin (tested in test_celery_app):
# GRACE + LEASE_SECONDS + RECOVERY_SWEEP_SECONDS + ENGINE_WRITE_TIMEOUT_S < DELIVERY_MARGIN_SECONDS.
STEP_CLEANUP_GRACE_S = 300
# A step still cleaning up this long after its cancel is logged (step_cleanup_waiting); quicker ones are not.
CLEANUP_NOTICE_S = 1.0
# Spec §16.4 #74, §16.5a #3: what a task that ran past the delivery limit says. Fixed; it holds no values.
DURATION_EXCEEDED = "duration_exceeded"
DURATION_EXCEEDED_MESSAGE = "The task ran past its delivery time limit"
CLAIMABLE = frozenset({TaskStatus.DRAFT.value, TaskStatus.QUEUED.value})
PIPELINE: Mapping[str, tuple[str, ...]] = {"draft": ("intake", "context", "plan"), "running": ("implement",)}
# Spec §16.4 #75: where a step's result may move a task, per pipeline; narrower than states.ALLOWED. Never to
# completed, cancelled or failed (failed only through StepResult.fail), and interrupt only from running.
# WP-4.1 adds validating to running, 3.2g waiting_approval. Anything else fails the task step_result_invalid.
ALLOWED_STEP_TARGETS: Mapping[str, frozenset[TaskStatus]] = {
    "draft": frozenset({TaskStatus.PLANNED, TaskStatus.NEEDS_CLARIFICATION}),
    "running": frozenset({TaskStatus.INTERRUPTED}),
}

Pipeline = Literal["draft", "running"]  # the keys of PIPELINE; an adapter picks fail or interrupt from it


def _pipeline_of(status: str) -> Pipeline:
    """The pipeline a claim's status runs; never guesses (``_claim`` hands over only these two)."""
    if status == "draft":
        return "draft"
    if status == "running":
        return "running"
    raise ValueError("pipeline must be draft or running")


Stopped = Literal[
    "transitioned",
    "failed",
    "step_unavailable",
    "planning_interrupted",
    "lease_lost",
    "status_changed",
    "pipeline_exhausted",
    "interrupted",
    "abandoned",
    "step_result_invalid",
    "duration_exceeded",
    "cancelled",
    "paused",
]

logger = get_logger(__name__)


@dataclass(frozen=True)
class StepContext:
    task_id: uuid.UUID
    project_id: uuid.UUID
    step: str
    checkpoint: Mapping[str, Any]
    lease: LeaseGuard  # for a write of the step's own (§16.5a #8); read its rules before use
    pipeline: Pipeline  # which pipeline runs the step: draft (planning) or running (§16.6.2 #83)
    # Engine-owned, new for each step attempt; the heartbeat fires it when the cancel flag is set (#102).
    cancel: CancelToken = field(default_factory=CancelToken)

    def __post_init__(self) -> None:
        if self.pipeline not in ("draft", "running"):
            raise ValueError("pipeline must be draft or running")


@dataclass(frozen=True)
class StepResult:
    """What a step asks the engine to write when it ends (spec §16.5):

    - ``done``: the step joins ``completed_steps`` and the pipeline goes on;
    - ``fail(error_code, message)``: the task fails; the step stays undone, so a retry runs it again;
    - ``transition(to, reason)``: the step is done and the task moves to ``to``, which must be in
      ``ALLOWED_STEP_TARGETS`` for the pipeline;
    - ``interrupt(reason)``: ``running -> interrupted`` with the step left undone, so a resume runs it again.

    The ``fail`` code and the ``interrupt`` reason are checked when the result is made (§16.5a #6): a bad one
    raises inside the step, a bug of the step (ruling R-T3c), never a status write.
    """

    kind: Literal["done", "fail", "transition", "interrupt"]
    error_code: str = ""
    message: str = ""
    to: TaskStatus | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.kind not in ("done", "fail", "transition", "interrupt"):
            raise ValueError("kind must be done, fail, transition or interrupt")
        if self.to is not None:
            object.__setattr__(self, "to", TaskStatus(self.to))  # a bad string raises ValueError here
        if self.kind == "transition" and self.to is None:
            raise ValueError("a transition needs a target status (to)")
        if self.kind == "fail":
            check_error_code(self.error_code, "error_code")
        elif self.kind == "interrupt":
            check_error_code(self.reason or "", "reason")

    @classmethod
    def done(cls) -> StepResult:
        return cls("done")

    @classmethod
    def fail(cls, error_code: str, message: str) -> StepResult:
        return cls("fail", error_code=error_code, message=message)

    @classmethod
    def transition(cls, to: TaskStatus, reason: str | None) -> StepResult:
        return cls("transition", to=TaskStatus(to), reason=reason)

    @classmethod
    def interrupt(cls, reason: str) -> StepResult:
        return cls("interrupt", reason=reason)


class StepAbandoned(Exception):
    """Raised by a step that gives up without a result (spec §16.5).

    The engine logs ``step_abandoned`` and writes nothing for the step: no ``step_finished`` event and no
    checkpoint. It then releases the lease under the lock (``_release_or_cancel``), where a set stop flag
    lands at the boundary: a cancel flag as ``cancelled`` and, for a ``running`` task, a pause flag as
    ``interrupted paused_by_user``, not through recovery's ``lease_expired``. Without a flag the delivery
    returns normally: a ``draft`` task is sent again by the dispatch sweep, and that claim counts a planning
    attempt; a ``running`` task is taken by the recovery sweep (``interrupted lease_expired``, N49).
    ``reason`` is logged, so it follows the ``error_code`` pattern.
    """

    def __init__(self, reason: str) -> None:
        check_error_code(reason, "reason")
        super().__init__(reason)
        self.reason = reason


Step = Callable[[StepContext], Awaitable[StepResult]]


@dataclass
class WorkflowPorts:
    sessions: async_sessionmaker[AsyncSession]
    bus: EventBus
    audit: AuditWriter
    worker_id: str
    max_active: int
    steps: Mapping[str, Step]
    heartbeat_s: float = HEARTBEAT_SECONDS
    lease_safety_s: float = LEASE_SAFETY_SECONDS
    delivery_limit_s: float = 3600.0  # per delivery, on the loop clock, from the claim (spec §16.4 #74)
    cleanup_grace_s: float = STEP_CLEANUP_GRACE_S  # a step's cleanup after the limit cancel (AG-13 C1)


@dataclass
class EngineOutcome:
    claim: ClaimResult
    ran: list[str] = field(default_factory=list)  # steps started in this delivery
    stopped: Stopped | None = None


class _Claim(NamedTuple):
    result: ClaimResult
    status: str | None  # the status the pipeline runs for; None when nothing is left to run
    todo: tuple[str, ...]
    stopped: Stopped | None = None  # why nothing runs when ``status`` is None


class _DeliveryLimit(Exception):
    """The delivery limit passed while a step ran; the step has been cancelled once and has ended."""


class _Cancelled(Exception):
    """The cancel flag was set: the engine wrote ``cancelled`` and released the lease (spec §16.7.2 #105)."""


class _Paused(Exception):
    """The pause flag was set at a step boundary: the engine wrote ``interrupted paused_by_user`` and released
    the lease (spec §16.7.5 C)."""


class _StatusChanged(Exception):
    """The task left the status its pipeline runs for; the lease has been released."""


class TaskEngine:
    def __init__(self, ports: WorkflowPorts) -> None:
        lease = lease_duration().total_seconds()
        if not (
            ports.heartbeat_s > 0
            and ports.lease_safety_s > 0
            and ports.heartbeat_s + ports.lease_safety_s < lease
        ):
            raise ValueError("heartbeat_s and lease_safety_s must be > 0 and sum to less than the lease")
        if not ports.delivery_limit_s > 0:
            raise ValueError("delivery_limit_s must be > 0")
        if not ports.cleanup_grace_s > 0:
            raise ValueError("cleanup_grace_s must be > 0")
        self._ports = ports

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[AsyncSession]:
        """A session whose first statement bounds lock and statement time, all within ENGINE_WRITE_TIMEOUT_S.

        On expiry the body is cancelled and ``asyncio.timeout`` raises ``TimeoutError`` (an ``Exception``).
        A ``commit_and_publish`` in the body publishes inside the same bound (spec §16.5a #7, F28): a hung
        publish ends the transaction like a hung statement.
        """
        async with asyncio.timeout(ENGINE_WRITE_TIMEOUT_S):
            async with self._ports.sessions() as db:
                await bound_transaction(db)
                yield db

    async def run(self, task_id: uuid.UUID) -> EngineOutcome:
        claim = await self._claim(task_id)
        outcome = EngineOutcome(claim.result)
        if claim.result is not ClaimResult.ACQUIRED:
            return outcome
        if claim.status is None:
            outcome.stopped = claim.stopped
            return outcome
        # The delivery limit runs from the committed claim (spec §16.4 #74).
        deadline = asyncio.get_running_loop().time() + self._ports.delivery_limit_s
        try:
            outcome.stopped = await self._drive(task_id, claim.status, claim.todo, outcome.ran, deadline)
        except LeaseLost:
            logger.warning("task_lease_lost", task_id=str(task_id))
            outcome.stopped = "lease_lost"
        except _StatusChanged:
            outcome.stopped = "status_changed"
        except _Cancelled:
            outcome.stopped = "cancelled"
        except _Paused:
            outcome.stopped = "paused"
        except asyncio.CancelledError:
            step = outcome.ran[-1] if outcome.ran else None
            logger.warning("task_engine_cancelled", task_id=str(task_id), step=step)
            await self._release_after_error(task_id)
            raise
        except StepAbandoned as abandoned:
            # Spec §16.5: nothing is written for the step; the sweeps take the task over (see StepAbandoned).
            step = outcome.ran[-1] if outcome.ran else None
            logger.warning("step_abandoned", task_id=str(task_id), step=step, reason=abandoned.reason)
            outcome.stopped = await self._release_after_abandon(task_id, claim.status)
        except Exception as exc:
            # Spec #43: logged with the task id, then raised again. The type only: the text may carry secrets.
            logger.error(
                "task_engine_failed",
                task_id=str(task_id),
                step=outcome.ran[-1] if outcome.ran else None,
                error_type=type(exc).__name__,
            )
            await self._release_after_error(task_id)
            raise
        return outcome

    async def _claim(self, task_id: uuid.UUID) -> _Claim:
        ports = self._ports
        async with self._transaction() as db:
            result = await claim_lease(
                db, task_id, ports.worker_id, max_active=ports.max_active, claimable=CLAIMABLE
            )
            if result is not ClaimResult.ACQUIRED:
                return _Claim(result, None, ())
            task = await db.scalar(select(Task).where(Task.id == task_id))
            assert task is not None  # the claim just locked the row
            completed = task.checkpoint.get("completed_steps", [])
            status: str | None
            stopped: Stopped | None = None
            if task.cancel_requested:
                # Read before the planning attempt is counted and before queued -> running (R-F6).
                await self._write_cancelled(db, task)
                status, stopped = None, "cancelled"
            elif task.status == TaskStatus.QUEUED:
                await transition(db, task, TaskStatus.RUNNING, reason=None, actor=ACTOR, audit=ports.audit)
                status = TaskStatus.RUNNING.value
            elif await count_planning_attempt(db, task_id) > MAX_PLANNING_ATTEMPTS:
                interrupted = f"Planning was interrupted {MAX_PLANNING_ATTEMPTS} times without finishing"
                await self._fail(db, task, "planning_interrupted", interrupted)
                await release_lease(db, task_id, ports.worker_id)
                status, stopped = None, "planning_interrupted"
            else:
                status = TaskStatus.DRAFT.value
            await commit_and_publish(db, ports.bus)
        todo = tuple(step for step in PIPELINE.get(status or "", ()) if step not in completed)
        return _Claim(result, status, todo, stopped)

    async def _drive(
        self, task_id: uuid.UUID, status: str, todo: tuple[str, ...], ran: list[str], deadline: float
    ) -> Stopped:
        loop = asyncio.get_running_loop()
        for step in todo:
            if loop.time() >= deadline:  # no step starts: an honest status, no step_finished (§16.5a #2)
                self._log_limit(task_id, None, cancelled=False)
                return await self._stop_before_step(task_id, status, step)
            # Before _start's renewal, so the heartbeat's H errs early.
            renewed_at = loop.time()
            context = await self._start(task_id, status, step)
            if context is None:
                return "step_unavailable"
            ran.append(step)
            over = loop.time() >= deadline  # past the limit after _start: finish the step honestly
            result = self._limit_result(status)
            if over:
                self._log_limit(task_id, step, cancelled=False)
            else:
                try:
                    result = await self._run_step(
                        task_id, self._ports.steps[step], context, renewed_at, deadline
                    )
                except _DeliveryLimit:
                    over = True
            stopped = await self._finish(task_id, status, step, result)
            if over:
                return DURATION_EXCEEDED
            if stopped is not None:
                return stopped
        stopped = await self._release_or_cancel(task_id, status, "pipeline_exhausted")
        if stopped == "pipeline_exhausted":
            logger.warning("pipeline_exhausted", task_id=str(task_id), status=status)
        return stopped

    @staticmethod
    def _log_limit(task_id: uuid.UUID, step: str | None, *, cancelled: bool) -> None:
        """The delivery limit ended the task's run (M1): ids, step and a flag only, never the owner.

        Logged before the next ``_locked`` reads the cancel and pause flags, so it can precede a ``paused`` or
        ``cancelled`` outcome (``task_paused`` or the cancel follows): the limit stopped the run, a flag
        decided the status.
        """
        logger.warning("task_delivery_limit", task_id=str(task_id), step=step, cancelled=cancelled)

    @staticmethod
    def _limit_result(status: str) -> StepResult:
        if status == TaskStatus.RUNNING.value:
            return StepResult.interrupt(DURATION_EXCEEDED)
        return StepResult.fail(DURATION_EXCEEDED, DURATION_EXCEEDED_MESSAGE)

    async def _stop_before_step(self, task_id: uuid.UUID, status: str, step: str) -> Stopped:
        """The limit passed between steps: write the honest status, with no step events (none started).

        A boundary: a set flag lands first (P13), and ``task_paused`` names ``step``, the step not started."""
        ports = self._ports
        async with self._transaction() as db:
            task = await self._locked(db, task_id, status, boundary=True, next_step=step)
            if status == TaskStatus.RUNNING.value:
                await transition(
                    db, task, TaskStatus.INTERRUPTED, reason=DURATION_EXCEEDED, actor=ACTOR, audit=ports.audit
                )
            else:
                await self._fail(db, task, DURATION_EXCEEDED, DURATION_EXCEEDED_MESSAGE)
            await release_lease(db, task_id, ports.worker_id)
            await commit_and_publish(db, ports.bus)
        return DURATION_EXCEEDED

    async def _release_or_cancel(self, task_id: uuid.UUID, status: str, released: Stopped) -> Stopped:
        """Release the lease of a delivery that ends without a terminal write of its own, but first read the
        stop flags under the lock (R-F3, R-F4): ``cancelled`` when the cancel flag is set, ``paused`` when the
        pause flag is (a boundary, with no next step), else ``released``. A lost lease writes nothing
        (``lease_lost``); a status changed from outside only releases (``status_changed``)."""
        try:
            async with self._transaction() as db:
                await self._locked(db, task_id, status, boundary=True)
                await release_lease(db, task_id, self._ports.worker_id)
                await commit_and_publish(db, self._ports.bus)
        except _Cancelled:
            return "cancelled"
        except _Paused:
            return "paused"
        except LeaseLost:
            logger.warning("task_lease_lost", task_id=str(task_id))
            return "lease_lost"
        except _StatusChanged:
            return "status_changed"
        return released

    async def _release_after_abandon(self, task_id: uuid.UUID, status: str) -> Stopped:
        """The ``StepAbandoned`` handler's release: ``_release_or_cancel``; a failed one is only logged."""
        try:
            return await self._release_or_cancel(task_id, status, "abandoned")
        except Exception as exc:
            logger.error("lease_release_failed", task_id=str(task_id), error_type=type(exc).__name__)
            return "abandoned"

    async def _locked(
        self,
        db: AsyncSession,
        task_id: uuid.UUID,
        status: str,
        *,
        finishing: tuple[str, str] | None = None,
        boundary: bool = False,
        next_step: str | None = None,
    ) -> Task:
        """Renew the lease (raises ``LeaseLost``) and load the task, which must still be in ``status``.

        The renewal locks the row until the caller commits, so the status read stays true for its writes.
        The reads come in this order: a changed status, then the cancel flag, then the pause flag.

        With the cancel flag set the task is written ``cancelled``, the lease released and the transaction
        committed, then ``_Cancelled`` is raised: the flag wins over every outcome but a lost lease. A
        ``finishing`` step (its name and the kind of its result) is then dropped in the same transaction:
        one ``step_finished`` event ``cancelled``, never a completed step.

        The pause flag is read only at a ``boundary`` (``_start``, ``_stop_before_step``,
        ``_release_or_cancel``) of a status in ``PAUSABLE`` (F9): the task is written ``interrupted
        paused_by_user``, the lease released and the transaction committed, ``task_paused`` names
        ``next_step`` (the step that will not start, or None), then ``_Paused`` is raised. ``_finish`` and
        ``_claim`` never read it: a step's result wins, and a ``queued`` task is never flagged.
        """
        await renew_lease(db, task_id, self._ports.worker_id)
        task = await db.scalar(select(Task).where(Task.id == task_id))
        assert task is not None  # the renewal found the row
        if task.status != status:
            await release_lease(db, task_id, self._ports.worker_id)
            await commit_and_publish(db, self._ports.bus)
            logger.info(
                "task_status_changed_outside", task_id=str(task_id), expected=status, found=task.status
            )
            raise _StatusChanged
        if task.cancel_requested:
            if finishing is not None:
                step, kind = finishing
                logger.warning("step_result_dropped", task_id=str(task_id), step=step, kind=kind)
                await self._step_finished(db, task_id, step, "cancelled")
            await self._write_cancelled(db, task)
            await commit_and_publish(db, self._ports.bus)
            raise _Cancelled
        if boundary and status in PAUSABLE and task.pause_requested:
            await self._write_paused(db, task)
            await commit_and_publish(db, self._ports.bus)
            logger.info("task_paused", task_id=str(task_id), step=next_step)
            raise _Paused
        return task

    async def _write_cancelled(self, db: AsyncSession, task: Task) -> None:
        """The engine's one write of a set cancel flag (spec §16.7.2 #105): ``cancelled`` with
        ``CANCEL_REASON`` and the lease released, in the caller's transaction (the caller commits)."""
        await transition(
            db, task, TaskStatus.CANCELLED, reason=CANCEL_REASON, actor=ACTOR, audit=self._ports.audit
        )
        await release_lease(db, task.id, self._ports.worker_id)

    async def _write_paused(self, db: AsyncSession, task: Task) -> None:
        """The engine's one write of a set pause flag (ADR-031): ``interrupted`` with ``PAUSE_REASON`` and the
        lease released, in the caller's transaction (the caller commits). ``transition`` resets the flag."""
        await transition(
            db, task, TaskStatus.INTERRUPTED, reason=PAUSE_REASON, actor=ACTOR, audit=self._ports.audit
        )
        await release_lease(db, task.id, self._ports.worker_id)

    async def _start(self, task_id: uuid.UUID, status: str, step: str) -> StepContext | None:
        ports = self._ports
        async with self._transaction() as db:
            # A boundary: a set flag lands before the step starts (no step_started), even a missing step's.
            task = await self._locked(db, task_id, status, boundary=True, next_step=step)
            if step not in ports.steps:
                await self._fail(db, task, "step_unavailable", f"No step is registered as {step}")
                await release_lease(db, task_id, ports.worker_id)
                await commit_and_publish(db, ports.bus)
                return None
            await db.execute(
                update(Task)
                .where(Task.id == task_id)
                .values(current_step=step)
                .execution_options(synchronize_session=False)
            )
            await emit_task_event(
                db, None, task_id, "task.step_started", {"step": step}, redactor=ports.audit.redactor
            )
            context = StepContext(
                task_id=task_id,
                project_id=task.project_id,
                step=step,
                checkpoint=task.checkpoint,
                lease=LeaseGuard(task_id, ports.worker_id),
                pipeline=_pipeline_of(status),
                cancel=CancelToken(),
            )
            await commit_and_publish(db, ports.bus)
        return context

    def _revoke(self) -> None:
        """Refuse every later renewal of this delivery's owner in this process (spec §16.6.2 #84)."""
        revoke_lease_owner(self._ports.worker_id)

    async def _run_step(
        self, task_id: uuid.UUID, step: Step, context: StepContext, renewed_at: float, deadline: float
    ) -> StepResult:
        """Run the step beside the heartbeat. At the deadline the step is cancelled ONCE (a second cancel
        would count against a later ``shield``, Python 3.11+) and the heartbeat keeps the lease while it
        cleans up; ``LeaseLost`` wins over the limit (spec §16.5a #3)."""
        loop = asyncio.get_running_loop()
        work = asyncio.ensure_future(step(context))
        beat = asyncio.create_task(self._heartbeat(task_id, renewed_at, context.cancel, context.step))
        beat_won = True  # also on an outer cancel: the step's own outcome is then dropped too
        work_cancelled = False
        overrun = False
        outer = False  # an outer cancel landed in a wait of the body (not held in ``_settle``)
        try:
            await asyncio.wait(
                (work, beat), timeout=max(deadline - loop.time(), 0), return_when=asyncio.FIRST_COMPLETED
            )
            if not work.done() and not beat.done():
                work_cancelled = True
                self._log_limit(task_id, context.step, cancelled=True)
                work.cancel()
                await asyncio.wait(
                    (work, beat), timeout=self._ports.cleanup_grace_s, return_when=asyncio.FIRST_COMPLETED
                )
                if not work.done() and not beat.done():
                    # AG-13 C1: the step hangs in its cleanup. Only the heartbeat is cancelled (never the step
                    # again): the lease lapses and recovery takes the task, so the slot is not pinned.
                    overrun = True
                    self._revoke()  # first: the step's holds stop at once
                    logger.error("step_cleanup_overrun", task_id=str(task_id), step=context.step)
                    beat.cancel()
            beat_won = beat.done()
        except asyncio.CancelledError:
            outer = True
            if not work.done():
                # R-C1: the step may swallow the cancel and is awaited below; its holds and the runtime
                # heartbeat of this owner must not keep renewing the lease meanwhile.
                self._revoke()
            raise
        finally:
            if not work_cancelled:
                work.cancel()  # the engine's only cancel of the step on this exit
            beat.cancel()
            held = await self._settle(task_id, context.step, work, beat)
            if (
                (held or beat_won or work_cancelled)
                and work.done()
                and not work.cancelled()
                and (error := work.exception())
            ):
                # Its type only: the text of a step's error may carry secrets.
                logger.error(
                    "step_error_dropped",
                    task_id=str(task_id),
                    step=context.step,
                    error_type=type(error).__name__,
                )
            if held or outer:
                self._log_held_drops(task_id, context.step, work, beat)
        if held:  # an outer cancel was held until the step ended; it wins over every outcome below
            # A bare re-raise on purpose: the cancel's message is not kept, and ``cancelling()`` stays
            # above 0, so an enclosing ``asyncio.timeout`` still converts it.
            raise asyncio.CancelledError
        if overrun:  # before beat.result(): the cancelled heartbeat would raise CancelledError there
            raise LeaseLost("the step overran its cleanup grace; the lease was let go")
        if beat_won:
            beat.result()  # the heartbeat only ends by raising LeaseLost
        if work_cancelled:
            if not work.cancelled() and work.exception() is None:
                # The step absorbed the cancel and handed a result back: the limit wins.
                logger.warning(
                    "step_result_dropped",
                    task_id=str(task_id),
                    step=context.step,
                    kind=(
                        returned.kind
                        if isinstance(returned := work.result(), StepResult)
                        else f"foreign:{type(returned).__name__}"
                    ),
                )
            raise _DeliveryLimit
        return work.result()

    @staticmethod
    def _log_held_drops(
        task_id: uuid.UUID, step: str, work: asyncio.Future[StepResult], beat: asyncio.Task[NoReturn]
    ) -> None:
        """An outer cancel wins (held in ``_settle``, or caught in the first wait): log what it dropped
        besides a step error (ids, kinds only)."""
        if not beat.cancelled() and isinstance(beat.exception(), LeaseLost):
            logger.warning("lease_lost_dropped", task_id=str(task_id), step=step)
        if not work.cancelled() and work.exception() is None:
            logger.warning(
                "step_result_dropped",
                task_id=str(task_id),
                step=step,
                kind=(
                    returned.kind
                    if isinstance(returned := work.result(), StepResult)
                    else f"foreign:{type(returned).__name__}"
                ),
            )

    async def _settle(
        self, task_id: uuid.UUID, step: str, work: asyncio.Future[StepResult], beat: asyncio.Task[NoReturn]
    ) -> int:
        """Wait until the step and the heartbeat have ended and return how many outer cancels were held.

        The wait for the step is unbounded by design (it must end before ``_run_step`` returns). Each outer
        ``CancelledError`` is counted and held, never passed on to the step: ``asyncio.wait`` does not cancel
        what it waits for (``gather`` did, a second cancel of the step: LOW-D2). The first one revokes the
        owner (R-C1), so no hold of the step renews the lease while it is awaited. A cleanup that outlasts
        ``CLEANUP_NOTICE_S`` leaves one line (so does a heartbeat that will not close): no hang is silent.
        """
        loop = asyncio.get_running_loop()
        notice_at = loop.time() + CLEANUP_NOTICE_S
        step_noticed = beat_noticed = False  # one line each: a step, then a heartbeat, that will not end
        held = 0
        while not (work.done() and beat.done()):
            noticing = not (beat_noticed if work.done() else step_noticed)
            try:
                await asyncio.wait(
                    (work, beat),
                    # Timed only until the notice due is logged; after it the wait is untimed (no spin).
                    timeout=max(notice_at - loop.time(), 0) if noticing else None,
                    return_when=asyncio.ALL_COMPLETED,
                )
            except asyncio.CancelledError:
                held += 1
                if not work.done():
                    self._revoke()
            if loop.time() < notice_at:
                continue
            if not work.done() and not step_noticed:
                step_noticed = True
                logger.warning("step_cleanup_waiting", task_id=str(task_id), step=step)
            elif work.done() and not beat.done() and not beat_noticed:
                beat_noticed = True
                logger.warning("heartbeat_close_waiting", task_id=str(task_id), step=step)
        for finished in (work, beat):
            if not finished.cancelled():
                finished.exception()  # retrieved here: nobody else reads a dropped error
        return held

    async def _heartbeat(
        self, task_id: uuid.UUID, last_ok: float, cancel: CancelToken, step: str
    ) -> NoReturn:
        """Renew the lease every ``heartbeat_s``; give up ``lease_safety_s`` early (R-T3h, §16.5a #5).

        ``H = last_ok + lease - lease_safety_s``, on the loop clock (``timeout_at`` reads it). Each try is
        bound by ``min(attempt + beat, H, attempt + ENGINE_WRITE_TIMEOUT_S)``, so no wait runs past H. The
        engine gives up (``LeaseLost``) when H has passed or when the timeout that fired was H itself, which
        does not depend on a clock reading. ``last_ok`` is taken before its renewal, so the database lease
        cannot have run out before ``last_ok + lease``; the safety also covers the close of a cancelled
        connection (about 2 s).

        The renewal also reads the stop flags. A cancel flag fires the step's token once (#102). A pause flag
        never does (#103: a pause waits for the step boundary); it is only logged, ``task_pause_pending``,
        once per step attempt (each attempt has its own heartbeat).
        """
        loop = asyncio.get_running_loop()
        beat = self._ports.heartbeat_s
        last_error: Exception | None = None  # the give-up names the failure that spent the margin
        pause_noticed = False
        while True:
            give_up_at = last_ok + lease_duration().total_seconds() - self._ports.lease_safety_s
            if give_up_at - loop.time() <= 0:
                self._give_up(task_id, last_error)
            await asyncio.sleep(min(beat, give_up_at - loop.time()))
            attempt = loop.time()
            bound = min(attempt + beat, give_up_at, attempt + ENGINE_WRITE_TIMEOUT_S)
            bounded = asyncio.timeout_at(bound)
            try:
                async with bounded:
                    async with self._transaction() as db:
                        flags = await renew_lease_flags(db, task_id, self._ports.worker_id)
                        await commit_and_publish(db, self._ports.bus)
            except LeaseLost:
                raise
            except Exception as exc:
                if loop.time() >= give_up_at or (bounded.expired() and bound >= give_up_at):
                    self._give_up(task_id, exc)
                logger.warning("lease_heartbeat_failed", task_id=str(task_id), error_type=type(exc).__name__)
                last_error = exc
            else:
                last_ok = attempt
                last_error = None
                if flags.cancel_requested and not cancel.cancelled:
                    cancel.cancel()
                    logger.info("task_cancel_signalled", task_id=str(task_id), step=step)
                if flags.pause_requested and not pause_noticed:
                    pause_noticed = True
                    logger.info("task_pause_pending", task_id=str(task_id), step=step)

    def _give_up(self, task_id: uuid.UUID, cause: Exception | None) -> NoReturn:
        """``cause`` is None only when no renewal failed before H passed (the step began past its margin)."""
        self._revoke()  # first: a step's hold must not renew what we give up
        why = {"error_type": type(cause).__name__} if cause else {"reason": "lease_margin_spent"}
        logger.warning("lease_heartbeat_gave_up", task_id=str(task_id), **why)
        raise LeaseLost(f"the lease of task {task_id} could not be renewed in time") from cause

    async def _finish(self, task_id: uuid.UUID, status: str, step: str, result: StepResult) -> Stopped | None:
        ports = self._ports
        async with self._transaction() as db:
            # The kind is read first so a dropped result can be named (ids and kinds only in the log).
            kind: str = result.kind if isinstance(result, StepResult) else f"foreign:{type(result).__name__}"
            task = await self._locked(db, task_id, status, finishing=(step, kind))
            stopped: Stopped | None = None
            allowed = ALLOWED_STEP_TARGETS.get(status, frozenset())
            # A step may hand back anything: a value that is not a StepResult, or a kind past __post_init__,
            # falls to ``case _`` and fails the task (L2, M5). The type name stands for a foreign value.
            # A foreign value's kind is never read from it, nor from its class name: "foreign:<type>" matches
            # no case, so a lookalike class named ``done`` or ``interrupt`` is refused too (AG-13 INFO-D4).
            target = TaskStatus.INTERRUPTED if kind == "interrupt" else getattr(result, "to", None)
            # One savepoint: a refused transition or fail_task also undoes the step's finish (ruling R-T3f).
            async with db.begin_nested():
                match kind:
                    case "done":
                        await self._step_finished(db, task_id, step, "done")
                    case "fail":
                        await self._step_finished(db, task_id, step, "failed")
                        await self._fail(db, task, result.error_code, result.message)
                        stopped = "failed"
                    case "transition" | "interrupt" if target not in allowed:  # before any done write
                        stopped = await self._fail_invalid_result(db, task, status, step, kind, target)
                    case "transition":
                        assert result.to is not None
                        await self._step_finished(db, task_id, step, "done")
                        await transition(
                            db, task, result.to, reason=result.reason, actor=ACTOR, audit=ports.audit
                        )
                        stopped = "transitioned"
                    case "interrupt":
                        # Left out of completed_steps: the interrupted step runs again on resume.
                        await self._step_finished(db, task_id, step, "interrupted")
                        await transition(
                            db,
                            task,
                            TaskStatus.INTERRUPTED,
                            reason=result.reason,
                            actor=ACTOR,
                            audit=ports.audit,
                        )
                        stopped = "interrupted"
                    case _:
                        stopped = await self._fail_invalid_result(db, task, status, step, kind, None)
            if stopped is not None:
                await release_lease(db, task_id, ports.worker_id)
            await commit_and_publish(db, ports.bus)
        return stopped

    async def _fail_invalid_result(
        self, db: AsyncSession, task: Task, status: str, step: str, kind: str, target: TaskStatus | None
    ) -> Stopped:
        """Spec §16.4 #75: a target outside ``ALLOWED_STEP_TARGETS[status]`` fails the task honestly and
        terminally, the step unfinished. Never raised: a raise would spend a planning attempt and send the
        task again, to the same refused result."""
        shown = target.value if target is not None else None
        if kind not in ("transition", "interrupt"):  # not a result the engine knows (L2, M5)
            message = f"Step {step} returned a result the engine does not understand"
        else:
            message = (
                f"Step {step} asked to move a {status} task to {shown or 'no status'}, which it may not do"
            )
        logger.error("step_result_invalid", task_id=str(task.id), step=step, kind=kind, target=shown)
        await self._step_finished(db, task.id, step, "failed")
        await self._fail(db, task, "step_result_invalid", message)
        return "step_result_invalid"

    async def _fail(self, db: AsyncSession, task: Task, error_code: str, message: str) -> None:
        await fail_task(
            db, task, error_code=error_code, message=message, actor=ACTOR, audit=self._ports.audit
        )

    async def _step_finished(
        self,
        db: AsyncSession,
        task_id: uuid.UUID,
        step: str,
        outcome: Literal["done", "failed", "interrupted", "cancelled"],
    ) -> None:
        """Emit ``task.step_finished``. Only a done step joins ``completed_steps``: a failed, interrupted or
        cancelled one only emits the event."""
        if outcome == "done":
            await add_completed_step(db, task_id, step)
        await emit_task_event(
            db,
            None,
            task_id,
            "task.step_finished",
            {"step": step, "status": outcome},
            redactor=self._ports.audit.redactor,
        )

    async def _release_after_error(self, task_id: uuid.UUID) -> None:
        """Best effort: a failed release is logged and the original error goes on."""
        try:
            async with self._transaction() as db:
                await release_lease(db, task_id, self._ports.worker_id)
                await commit_and_publish(db, self._ports.bus)
        except Exception as exc:
            logger.error("lease_release_failed", task_id=str(task_id), error_type=type(exc).__name__)
