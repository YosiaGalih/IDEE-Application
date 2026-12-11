# ruff: noqa: F811 - the shared fixtures are imported by name and used as arguments
"""AC-17, end to end: the pause and resume routes, the real engine, recovery and the dispatch sweep
(WP-3.2f2 Task 7; TEST_STRATEGY AC-17; spec WP-3.2 §16.7.5, §16.7.6).

The route, the engine, ``recover_expired`` and ``redispatch_orphans`` run in one event loop over one real
PostgreSQL. The app is the real one; only the dispatcher on its dependencies is a ``RecordingDispatcher``
(the autouse fixture imported from the route tests), so no test reaches the Celery queue. Every status is
read from the database. The second step of the ``running`` pipeline is named ``test`` (C1), through the
``two_steps`` fixture of ``test_engine_pause``; the R-G1 test keeps the real one-step pipeline.

Timing: nothing here waits on a guess. A step that must be in flight when a request arrives sets an
``asyncio.Event`` when it starts and blocks on another until the test lets it go; the pending pause is awaited
through the engine's own ``task_pause_pending`` log line (the heartbeat beats every 0.1 s, ``heartbeat_s``).
Every wait is bounded by ``asyncio.wait_for`` (``BOUND_S``), so a hang fails the test and never hangs the
suite, and a ``finally`` cancels the engine runs that are left.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator, Awaitable
from contextlib import asynccontextmanager
from typing import Any, cast

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from structlog.testing import capture_logs

from app.core.db import make_sessionmaker
from app.models.tasks import Task
from app.workflow.dispatch import redispatch_orphans
from app.workflow.engine import EngineOutcome, StepContext, StepResult
from app.workflow.lease import ClaimResult
from app.workflow.recovery import recover_expired
from app.workflow.states import Actor, TaskStatus, transition
from tests.integration.test_engine import (
    AUDIT,
    PLANNING,
    Steps,
    make_engine,
)
from tests.integration.test_engine import (
    row as task_row,
)
from tests.integration.test_engine_pause import run, two_steps, wait_for_log  # noqa: F401
from tests.integration.test_projects import (  # noqa: F401 - fixtures shared with the projects tests
    app,
    clean_state,
    owner,
    owner_id,
    workspace_root,
)
from tests.integration.test_task_cancel_api import csrf, one_task, place
from tests.integration.test_task_pause_resume_api import (  # noqa: F401 - dispatcher: the autouse recorder
    PAUSE,
    RESUME,
    audits,
    dispatcher,
    error_of,
)
from tests.integration.test_tasks_api import open_gate  # noqa: F401
from tests.runtime_fakes import RecordingBus
from tests.task_control_fakes import RecordingDispatcher

BOUND_S = 15.0


async def within(awaitable: Awaitable[Any]) -> Any:
    return await asyncio.wait_for(awaitable, timeout=BOUND_S)


async def column(engine: AsyncEngine, task_id: str, name: str) -> Any:
    assert name in {"pause_requested", "completed_at", "error_code", "error_message", "status"}
    async with engine.connect() as conn:
        return await conn.scalar(
            text(f"SELECT {name} FROM tasks WHERE id = :id"),  # noqa: S608 - name is asserted above
            {"id": uuid.UUID(task_id)},
        )


def sessions_of(engine: AsyncEngine) -> Any:
    return make_sessionmaker(engine)


async def resume_of(owner: httpx.AsyncClient, task_id: str) -> httpx.Response:
    return await owner.post(RESUME.format(task_id), headers=csrf(owner))


async def pause_of(owner: httpx.AsyncClient, task_id: str) -> httpx.Response:
    return await owner.post(PAUSE.format(task_id), headers=csrf(owner))


async def run_to_the_end(
    engine: AsyncEngine, task_id: str, steps: Steps, names: tuple[str, ...], *, worker: str = "w-run"
) -> EngineOutcome:
    task_engine = make_engine(engine, RecordingBus(), steps.registry(*names), worker=worker, heartbeat_s=0.1)
    return await run(task_engine, uuid.UUID(task_id))


@asynccontextmanager
async def running(*coroutines: Awaitable[Any]) -> AsyncIterator[list[asyncio.Task[Any]]]:
    """Engine runs as tasks of this loop; whatever is left at the end is cancelled (teardown)."""
    tasks = [asyncio.ensure_future(coroutine) for coroutine in coroutines]
    try:
        yield tasks
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def pause_at_a_boundary(
    owner: httpx.AsyncClient, engine: AsyncEngine, steps_ran: list[str] | None = None
) -> tuple[str, Steps, EngineOutcome]:
    """A queued task, ``implement`` held open, a pause requested while it runs, then the step let go.

    Returns the task id, the steps and the outcome of the run that stopped at the boundary before ``test``.
    """
    task_id = await one_task(owner)
    await place(engine, task_id, "queued")
    entered, release = asyncio.Event(), asyncio.Event()

    async def implement(context: StepContext) -> StepResult:
        entered.set()
        await release.wait()
        return StepResult.done()

    steps = Steps(implement=implement)
    task_engine = make_engine(
        engine, RecordingBus(), steps.registry("implement", "test"), worker="w-pause", heartbeat_s=0.1
    )
    with capture_logs() as logs:
        async with running(run(task_engine, uuid.UUID(task_id))) as [handle]:
            try:
                await within(entered.wait())
                paused = await within(pause_of(owner, task_id))
                assert paused.status_code == 200, paused.text
                data = paused.json()["data"]
                assert (data["status"], data["pause_requested"]) == ("running", True)
                await wait_for_log(
                    cast("list[dict[str, Any]]", logs), "task_pause_pending"
                )  # the heartbeat saw the flag
                assert steps.calls[0].cancel.cancelled is False  # a pause never fires the step's token
                assert not handle.done()  # the step is still running: the pause waits for the boundary
            finally:
                release.set()
            outcome = await within(handle)
    return task_id, steps, outcome


# --- resume after a lost worker ---


async def test_resume_after_worker_loss_skips_completed_steps(
    owner: httpx.AsyncClient,
    open_gate: None,
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    two_steps: None,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", expired=True, checkpoint={"completed_steps": ["implement"]})

    result = await recover_expired(sessions_of(engine), RecordingBus(), AUDIT)
    assert result.recovered == 1
    lost = await task_row(engine, uuid.UUID(task_id))
    assert (lost.status, lost.status_reason, lost.lease_owner) == ("interrupted", "lease_expired", None)

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    body = response.json()
    assert (body["status"], body["data"]["status"]) == ("accepted", "queued")
    assert body["meta"]["dispatch"] == "sent"
    assert dispatcher.sent == [uuid.UUID(task_id)]
    queued = await task_row(engine, uuid.UUID(task_id))
    assert queued.checkpoint["dispatch"]["at"] is not None  # stamped, so the sweep can find a lost enqueue
    assert queued.checkpoint["completed_steps"] == ["implement"]

    steps = Steps()
    outcome = await run_to_the_end(engine, task_id, steps, ("implement", "test"))
    assert outcome.claim is ClaimResult.ACQUIRED
    assert outcome.ran == ["test"]  # implement was done before the worker was lost
    assert steps.names == ["test"]


# --- pause at a boundary, resume from the checkpoint ---


async def test_pause_stops_at_the_next_step_boundary(
    owner: httpx.AsyncClient, open_gate: None, engine: AsyncEngine, two_steps: None
) -> None:
    task_id, steps, outcome = await pause_at_a_boundary(owner, engine)

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
    assert steps.names == ["implement"]  # test never started
    after = await task_row(engine, uuid.UUID(task_id))
    assert (after.status, after.status_reason, after.error_code) == ("interrupted", "paused_by_user", None)
    assert after.checkpoint["completed_steps"] == ["implement"]
    assert (after.lease_owner, after.lease_expires_at) == (None, None)
    assert await column(engine, task_id, "pause_requested") is False
    assert len(await audits(engine, task_id, "task.pause_requested")) == 1


async def test_resume_after_pause_continues_from_checkpoint(
    owner: httpx.AsyncClient,
    open_gate: None,
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    two_steps: None,
) -> None:
    task_id, _, outcome = await pause_at_a_boundary(owner, engine)
    assert outcome.stopped == "paused"

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert response.json()["data"]["status"] == "queued"
    assert response.json()["meta"]["dispatch"] == "sent"
    assert dispatcher.sent == [uuid.UUID(task_id)]

    steps = Steps()
    resumed = await run_to_the_end(engine, task_id, steps, ("implement", "test"), worker="w-resume")
    assert (resumed.claim, resumed.ran) == (ClaimResult.ACQUIRED, ["test"])
    assert steps.names == ["test"]


# --- retry of a failed task ---


async def test_retry_failed_planning_starts_planning_again(
    owner: httpx.AsyncClient, open_gate: None, engine: AsyncEngine, dispatcher: RecordingDispatcher
) -> None:
    task_id = await one_task(owner)
    attempts = {"context": 0}

    async def context(_: StepContext) -> StepResult:
        attempts["context"] += 1
        if attempts["context"] == 1:
            return StepResult.fail("context_unavailable", "no context")
        return StepResult.done()

    steps = Steps(context=context)
    failed = await run_to_the_end(engine, task_id, steps, PLANNING)
    assert (failed.claim, failed.ran, failed.stopped) == (
        ClaimResult.ACQUIRED,
        ["intake", "context"],
        "failed",
    )
    before = await task_row(engine, uuid.UUID(task_id))
    assert (before.status, before.error_code) == ("failed", "context_unavailable")
    assert before.checkpoint["completed_steps"] == ["intake"]
    assert before.checkpoint["dispatch"]["planning_attempts"] == 1
    assert (
        await column(engine, task_id, "completed_at") is not None
    )  # a finished run, so null below means reset

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert response.json()["data"]["status"] == "draft"
    assert dispatcher.sent == [uuid.UUID(task_id)]
    after = await task_row(engine, uuid.UUID(task_id))
    assert (after.status, after.status_reason) == ("draft", "resumed_by_user")
    assert after.checkpoint["completed_steps"] == []  # the planning steps are dropped
    assert after.checkpoint["dispatch"]["planning_attempts"] == 0
    assert (after.error_code, after.error_message) == (None, None)
    assert await column(engine, task_id, "completed_at") is None

    again = Steps()
    outcome = await run_to_the_end(engine, task_id, again, PLANNING, worker="w-replan")
    assert outcome.claim is ClaimResult.ACQUIRED
    assert again.names == list(PLANNING)  # intake, context and plan run again


async def test_retry_failed_execution_keeps_completed_steps(
    owner: httpx.AsyncClient,
    open_gate: None,
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    two_steps: None,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "queued")

    async def broken(_: StepContext) -> StepResult:
        return StepResult.fail("test_failed", "the tests failed")

    failed = await run_to_the_end(engine, task_id, Steps(test=broken), ("implement", "test"))
    assert (failed.ran, failed.stopped) == (["implement", "test"], "failed")

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert response.json()["data"]["status"] == "queued"
    kept = await task_row(engine, uuid.UUID(task_id))
    assert kept.checkpoint["completed_steps"] == ["implement"]  # an execution retry keeps them

    steps = Steps()
    outcome = await run_to_the_end(engine, task_id, steps, ("implement", "test"), worker="w-retry")
    assert (outcome.claim, outcome.ran) == (ClaimResult.ACQUIRED, ["test"])
    assert steps.names == ["test"]


async def test_retry_after_a_rejected_planning_approval_replans(
    owner: httpx.AsyncClient, open_gate: None, engine: AsyncEngine, dispatcher: RecordingDispatcher
) -> None:
    """N78: ``draft -> waiting_approval -> failed``; the route skips the wait and replans from ``draft``."""
    task_id = await one_task(owner)
    await place(engine, task_id, "draft", checkpoint={"completed_steps": list(PLANNING)})
    async with sessions_of(engine)() as session:
        task = await session.get(Task, uuid.UUID(task_id))
        assert task is not None
        actor = Actor("system", "engine")
        await transition(
            session, task, TaskStatus.WAITING_APPROVAL, reason="approval", actor=actor, audit=AUDIT
        )
        await transition(session, task, TaskStatus.FAILED, reason="rejected", actor=actor, audit=AUDIT)
        await session.commit()

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert response.json()["data"]["status"] == "draft"  # not queued: planning was the phase
    assert (await task_row(engine, uuid.UUID(task_id))).checkpoint["completed_steps"] == []

    steps = Steps()
    outcome = await run_to_the_end(engine, task_id, steps, PLANNING)
    assert outcome.claim is ClaimResult.ACQUIRED
    assert steps.names == list(PLANNING)


async def test_a_resumed_budget_failure_fails_honestly_again(
    owner: httpx.AsyncClient,
    open_gate: None,
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    two_steps: None,
) -> None:
    """F13 / R-G3: a retry of ``failed budget_exceeded`` is accepted, and the engine does not pretend it
    worked: the step that hits the budget again ends the task ``failed budget_exceeded`` again.

    The budget failure is a scripted step (``StepResult.fail("budget_exceeded")``), not ``BudgetGuard``: this
    proves the retry neither skips the failed step nor keeps the old error, not the guard itself, which
    ``test_budget.py`` covers.
    """
    task_id = await one_task(owner)
    await place(engine, task_id, "queued")

    async def over_budget(_: StepContext) -> StepResult:
        return StepResult.fail("budget_exceeded", "The task budget is used up")

    steps = Steps(test=over_budget)
    first = await run_to_the_end(engine, task_id, steps, ("implement", "test"))
    assert (first.ran, first.stopped) == (["implement", "test"], "failed")
    assert (await column(engine, task_id, "status"), await column(engine, task_id, "error_code")) == (
        "failed",
        "budget_exceeded",
    )

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert await column(engine, task_id, "error_code") is None  # cleared by the retry itself

    second = await run_to_the_end(engine, task_id, steps, ("implement", "test"), worker="w-again")
    assert (second.claim, second.ran, second.stopped) == (ClaimResult.ACQUIRED, ["test"], "failed")
    assert steps.names == ["implement", "test", "test"]  # implement was kept; test ran, and failed, again
    assert (await column(engine, task_id, "status"), await column(engine, task_id, "error_code")) == (
        "failed",
        "budget_exceeded",
    )


# --- the sweep ---


async def test_lost_resume_enqueue_is_resent_by_the_sweep(
    owner: httpx.AsyncClient, open_gate: None, engine: AsyncEngine, app: Any
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    app.state.dependencies.dispatcher = RecordingDispatcher(fail={uuid.UUID(task_id)})  # the broker is down

    response = await resume_of(owner, task_id)
    assert response.status_code == 202, response.text
    assert response.json()["meta"]["dispatch"] == "deferred"
    assert response.json()["data"]["status"] == "queued"  # the resume is committed; only the enqueue was lost

    sweep = RecordingDispatcher()
    result = await redispatch_orphans(sessions_of(engine), sweep, max_active=5, grace_s=0)
    assert (result.dispatched, result.failed) == (1, 0)
    assert sweep.sent == [uuid.UUID(task_id)]


async def test_a_resent_resume_runs_the_remaining_step_once(
    owner: httpx.AsyncClient,
    open_gate: None,
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    two_steps: None,
) -> None:
    """Review Focus 5: the resume was sent, and the sweep sends it again; two workers take the delivery and
    the remaining step runs exactly once, under one lease."""
    task_id = await one_task(owner)
    await place(
        engine,
        task_id,
        "interrupted",
        status_reason="paused_by_user",
        checkpoint={"completed_steps": ["implement"]},
    )
    response = await resume_of(owner, task_id)
    assert (response.status_code, response.json()["meta"]["dispatch"]) == (202, "sent")
    sweep = RecordingDispatcher()
    resent = await redispatch_orphans(sessions_of(engine), sweep, max_active=5, grace_s=0)
    assert resent.dispatched == 1 and sweep.sent == [uuid.UUID(task_id)]

    entered, release = asyncio.Event(), asyncio.Event()

    async def test_step(_: StepContext) -> StepResult:
        entered.set()
        await release.wait()
        return StepResult.done()

    steps = Steps(test=test_step)
    registry = ("implement", "test")
    engines = [
        make_engine(engine, RecordingBus(), steps.registry(*registry), worker=name, heartbeat_s=0.1)
        for name in ("w-a", "w-b")
    ]
    async with running(*(run(each, uuid.UUID(task_id)) for each in engines)) as handles:
        try:
            await within(entered.wait())
            # The loser's claim is refused at once; the winner is still inside its step.
            finished, _ = await within(asyncio.wait(handles, return_when=asyncio.FIRST_COMPLETED))
            assert len(finished) == 1
        finally:
            release.set()
        outcomes = [await within(handle) for handle in handles]

    assert [o.ran for o in sorted(outcomes, key=lambda o: o.ran, reverse=True)] == [["test"], []]
    assert sum(o.claim is ClaimResult.ACQUIRED for o in outcomes) == 1
    assert steps.names == ["test"]  # exactly once


# --- R-G1 ---


async def test_resume_with_no_remaining_step_is_409(
    owner: httpx.AsyncClient, open_gate: None, engine: AsyncEngine, dispatcher: RecordingDispatcher
) -> None:
    """R-G1, with the real one-step pipeline: a pause that lands after the last step has nothing to resume."""
    task_id = await one_task(owner)
    await place(engine, task_id, "queued")

    async def implement(_: StepContext) -> StepResult:
        paused = await pause_of(owner, task_id)  # while the step runs: the flag lands at the release
        assert paused.status_code == 200, paused.text
        return StepResult.done()

    steps = Steps(implement=implement)
    outcome = await run_to_the_end(engine, task_id, steps, ("implement",))
    assert (outcome.ran, outcome.stopped) == (["implement"], "paused")
    parked = await task_row(engine, uuid.UUID(task_id))
    assert (parked.status, parked.status_reason) == ("interrupted", "paused_by_user")

    response = await resume_of(owner, task_id)
    assert response.status_code == 409, response.text
    error = error_of(response)
    assert (error["code"], error["details"]) == ("CONFLICT", [{"reason": "no_remaining_step"}])
    assert await column(engine, task_id, "status") == "interrupted"  # unchanged
    assert await audits(engine, task_id, "task.resume_requested") == []
    assert dispatcher.sent == []
