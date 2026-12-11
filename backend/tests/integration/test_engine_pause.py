# ruff: noqa: F811 - make_task, the fixture of test_engine, is imported by name and used as an argument
"""The engine's pause read points (spec WP-3.2 §16.7.5 C: #103, #104, R-T3g, P13; §16.7.6 rebuild rulings).

A pause request lands only at a step boundary of a pausable status: before a step starts (``_start``), when
the delivery limit stops the run between steps (``_stop_before_step``) and at the release of a delivery that
ends without a write of its own (``_release_or_cancel``). A step's own result always wins (``_finish`` never
reads the flag), a cancel wins over a pause, and the heartbeat never fires the step's token for a pause.

Fake steps, a real database. The second step of the ``running`` pipeline is named ``test`` (C1).
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from structlog.testing import capture_logs

from app.core.db import make_sessionmaker
from app.workflow import engine as engine_module
from app.workflow.engine import (
    EngineOutcome,
    StepAbandoned,
    StepContext,
    StepResult,
    Stopped,
    TaskEngine,
)
from app.workflow.lease import ClaimResult
from app.workflow.states import TaskStatus
from tests.integration.test_engine import (
    PLANNING,
    Steps,
    changed,
    events,
    finished,
    kinds,
    make_engine,
    make_task,  # noqa: F401 - a fixture, used by name as an argument
    other_tasks,
    row,
    set_cancel_flag,
    started,
)
from tests.runtime_fakes import RecordingBus

RUN_BOUND_S = 15.0  # every run is bounded: a hang fails the test, it never hangs the suite


@pytest.fixture
def two_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    """The ``running`` pipeline with a second step, so a pause can land before a step starts."""
    monkeypatch.setattr(
        engine_module, "PIPELINE", {**engine_module.PIPELINE, "running": ("implement", "test")}
    )


async def wait_for_log(logs: list[dict[str, Any]], event: str, *, within: float = 5.0) -> dict[str, Any]:
    """The first captured log line named ``event``, waited for up to ``within`` seconds (no fixed sleep)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + within
    while True:
        for line in logs:
            if line["event"] == event:
                return line
        if loop.time() >= deadline:
            raise AssertionError(f"no {event} log within {within} s")
        await asyncio.sleep(0.01)


async def set_pause_flag(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    """As the API sets it: the flag only, no version bump."""
    async with make_sessionmaker(engine)() as session:
        await session.execute(text("UPDATE tasks SET pause_requested = true WHERE id = :id"), {"id": task_id})
        await session.commit()


async def pause_flag(engine: AsyncEngine, task_id: uuid.UUID) -> bool:
    async with engine.connect() as conn:
        return bool(
            await conn.scalar(text("SELECT pause_requested FROM tasks WHERE id = :id"), {"id": task_id})
        )


async def interrupted_by(engine: AsyncEngine, task_id: uuid.UUID) -> list[tuple[str, str, str | None]]:
    """(actor type, actor id, reason) of each audited move to ``interrupted``."""
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT actor_type, actor_id, metadata->>'reason' AS reason FROM audit_events "
                "WHERE action = 'task.status_changed' AND resource_id = :id "
                "AND metadata->>'to' = 'interrupted' ORDER BY id"
            ),
            {"id": str(task_id)},
        )
        return [(r.actor_type, r.actor_id, r.reason) for r in rows]


def named(logs: list[dict[str, Any]], event: str) -> list[dict[str, Any]]:
    return [line for line in logs if line["event"] == event]


async def run(task_engine: TaskEngine, task_id: uuid.UUID) -> EngineOutcome:
    return await asyncio.wait_for(task_engine.run(task_id), timeout=RUN_BOUND_S)


def flags_then(engine: AsyncEngine, task_id: uuid.UUID, result: StepResult) -> Any:
    async def step(_: StepContext) -> StepResult:
        await set_pause_flag(engine, task_id)
        return result

    return step


async def assert_paused(engine: AsyncEngine, task_id: uuid.UUID) -> None:
    after = await row(engine, task_id)
    assert (after.status, after.status_reason, after.error_code) == ("interrupted", "paused_by_user", None)
    assert (after.lease_owner, after.lease_expires_at) == (None, None)
    assert await pause_flag(engine, task_id) is False  # reset by the transition itself
    assert await interrupted_by(engine, task_id) == [("system", "engine", "paused_by_user")]


async def test_pause_lands_at_the_next_step_start(engine: AsyncEngine, make_task, two_steps) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task("queued")
    steps = Steps(implement=flags_then(engine, task_id, StepResult.done()))

    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement", "test"), heartbeat_s=30), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
    assert steps.names == ["implement"]
    await assert_paused(engine, task_id)
    after = await row(engine, task_id)
    assert after.checkpoint["completed_steps"] == ["implement"]  # R-T3g: the done step is kept
    stored = [(kind, payload) for _, kind, payload in await events(engine, task_id)]
    assert stored == [
        changed("queued", "running", None),
        started("implement"),
        finished("implement"),
        changed("running", "interrupted", "paused_by_user"),
    ]
    assert started("test") not in stored  # the paused step never started
    [paused] = named(logs, "task_paused")
    assert (paused["task_id"], paused["step"]) == (str(task_id), "test")
    assert set(paused) <= {"event", "log_level", "task_id", "step"}
    assert other_tasks() == []


async def test_pause_before_the_first_start(
    engine: AsyncEngine,
    make_task,  # type: ignore[no-untyped-def]
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec §16.7.6 #20: the flag lands between the claim (``queued -> running``) and the first ``_start``."""
    task_id = await make_task("queued")
    start = TaskEngine._start

    async def flag_then_start(self: TaskEngine, *args: Any) -> Any:
        await set_pause_flag(engine, task_id)
        return await start(self, *args)

    monkeypatch.setattr(TaskEngine, "_start", flag_then_start)
    steps = Steps()

    with capture_logs() as logs:
        outcome = await run(make_engine(engine, RecordingBus(), steps.registry("implement")), task_id)

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, [], "paused")
    assert steps.names == []
    await assert_paused(engine, task_id)
    assert "completed_steps" not in (await row(engine, task_id)).checkpoint
    assert await kinds(engine, task_id) == [
        changed("queued", "running", None),
        changed("running", "interrupted", "paused_by_user"),
    ]
    [paused] = named(logs, "task_paused")
    assert paused["step"] == "implement"
    assert other_tasks() == []


async def test_pause_wins_over_a_missing_step(engine: AsyncEngine, make_task, two_steps) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task("queued")
    steps = Steps(implement=flags_then(engine, task_id, StepResult.done()))

    outcome = await run(
        make_engine(engine, RecordingBus(), steps.registry("implement"), heartbeat_s=30), task_id
    )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")  # not step_unavailable
    await assert_paused(engine, task_id)
    assert (await row(engine, task_id)).error_message is None


@pytest.mark.parametrize("flagged", [True, False])
async def test_pause_wins_over_the_delivery_limit_between_steps(
    engine: AsyncEngine,
    make_task,  # type: ignore[no-untyped-def]
    two_steps: None,
    monkeypatch: pytest.MonkeyPatch,
    flagged: bool,
) -> None:
    """P13 (spec §16.7.6 #18, M1): the limit is 2.0 s and the wrapper sleeps 2.2 s after ``implement``'s
    finish, so ``test`` never starts and ``_stop_before_step`` runs; no 0.3 s budget. Without the flag the
    same run ends ``duration_exceeded``."""
    task_id = await make_task("queued")
    finish = TaskEngine._finish

    async def late_pause(self: TaskEngine, *args: Any) -> Any:
        stopped = await finish(self, *args)
        assert stopped is None  # implement was done; the next loop meets the limit
        if flagged:
            await set_pause_flag(engine, task_id)
        await asyncio.sleep(2.2)
        return stopped

    monkeypatch.setattr(TaskEngine, "_finish", late_pause)
    steps = Steps()

    with capture_logs() as logs:
        outcome = await run(
            make_engine(
                engine,
                RecordingBus(),
                steps.registry("implement", "test"),
                heartbeat_s=30,
                delivery_limit_s=2.0,
            ),
            task_id,
        )

    assert steps.names == ["implement"]
    after = await row(engine, task_id)
    assert after.checkpoint["completed_steps"] == ["implement"]
    if flagged:
        assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
        await assert_paused(engine, task_id)
        [paused] = named(logs, "task_paused")
        assert (paused["task_id"], paused["step"]) == (str(task_id), "test")  # F2: the step not started
    else:
        assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "duration_exceeded")
        assert (after.status, after.status_reason) == ("interrupted", "duration_exceeded")
        assert named(logs, "task_paused") == []
    assert other_tasks() == []


async def test_pause_lands_at_an_exhausted_pipeline(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """The real ``PIPELINE`` (one ``running`` step): the pause lands at the exhausted release."""
    task_id = await make_task("queued")
    steps = Steps(implement=flags_then(engine, task_id, StepResult.done()))

    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement"), heartbeat_s=30), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
    await assert_paused(engine, task_id)
    assert (await row(engine, task_id)).checkpoint["completed_steps"] == ["implement"]
    assert await kinds(engine, task_id) == [
        changed("queued", "running", None),
        started("implement"),
        finished("implement"),
        changed("running", "interrupted", "paused_by_user"),
    ]
    [paused] = named(logs, "task_paused")
    assert (paused["task_id"], paused["step"]) == (str(task_id), None)  # F2: no next step
    assert named(logs, "pipeline_exhausted") == []
    assert other_tasks() == []


async def test_pause_after_an_abandoned_step(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task("queued")

    async def flags_then_abandons(_: StepContext) -> StepResult:
        await set_pause_flag(engine, task_id)
        raise StepAbandoned("provider_gone")

    steps = Steps(implement=flags_then_abandons)
    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement"), heartbeat_s=30), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
    await assert_paused(engine, task_id)
    assert "completed_steps" not in (await row(engine, task_id)).checkpoint  # an abandoned step is not done
    assert await kinds(engine, task_id) == [
        changed("queued", "running", None),
        started("implement"),
        changed("running", "interrupted", "paused_by_user"),
    ]
    [abandoned] = named(logs, "step_abandoned")
    assert (abandoned["step"], abandoned["reason"]) == ("implement", "provider_gone")
    [paused] = named(logs, "task_paused")
    assert paused["step"] is None
    assert other_tasks() == []


@pytest.mark.parametrize(
    ("result", "stopped", "status", "reason"),
    [
        (StepResult.fail("model_error", "m"), "failed", "failed", "model_error"),
        (StepResult.interrupt("provider_not_ready"), "interrupted", "interrupted", "provider_not_ready"),
        (
            StepResult.transition(TaskStatus.INTERRUPTED, "operator_hold"),
            "transitioned",
            "interrupted",
            "operator_hold",
        ),
    ],
    ids=["fail", "interrupt", "transition"],
)
async def test_finish_does_not_read_pause(
    engine: AsyncEngine,
    make_task,  # type: ignore[no-untyped-def]
    two_steps: None,
    result: StepResult,
    stopped: Stopped,
    status: str,
    reason: str,
) -> None:
    """The step's own result wins over a flag set while it ran, and its transition resets the flag."""
    task_id = await make_task("queued")
    steps = Steps(implement=flags_then(engine, task_id, result))

    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement", "test"), heartbeat_s=30), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], stopped)
    after = await row(engine, task_id)
    assert (after.status, after.status_reason, after.lease_owner) == (status, reason, None)
    assert await pause_flag(engine, task_id) is False
    assert named(logs, "task_paused") == []
    assert other_tasks() == []


async def test_the_delivery_limit_during_a_step_wins_over_pause(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task("queued")

    async def flags_and_hangs(_: StepContext) -> StepResult:
        await set_pause_flag(engine, task_id)
        await asyncio.sleep(10)
        return StepResult.done()

    steps = Steps(implement=flags_and_hangs)
    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement"), delivery_limit_s=1.0), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "duration_exceeded")
    after = await row(engine, task_id)
    assert (after.status, after.status_reason, after.lease_owner) == (
        "interrupted",
        "duration_exceeded",
        None,
    )
    assert await pause_flag(engine, task_id) is False
    assert named(logs, "task_paused") == []
    assert other_tasks() == []


async def test_cancel_wins_over_pause(
    engine: AsyncEngine,
    make_task,  # type: ignore[no-untyped-def]
    two_steps: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Spec §16.7.6 #2 (F1): both flags land after ``_finish(implement)`` returned; ``_start(test)`` reads
    the cancel first. A ``_locked`` that reads the pause before the cancel turns this test red."""
    task_id = await make_task("queued")
    finish = TaskEngine._finish

    async def both_flags_after_implement(self: TaskEngine, *args: Any) -> Any:
        stopped = await finish(self, *args)
        assert stopped is None
        await set_pause_flag(engine, task_id)
        await set_cancel_flag(engine, task_id)
        return stopped

    monkeypatch.setattr(TaskEngine, "_finish", both_flags_after_implement)
    steps = Steps()

    with capture_logs() as logs:
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement", "test"), heartbeat_s=30), task_id
        )

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "cancelled")
    after = await row(engine, task_id)
    assert (after.status, after.status_reason, after.lease_owner) == ("cancelled", "cancel_requested", None)
    assert await pause_flag(engine, task_id) is False
    assert named(logs, "task_paused") == []
    assert other_tasks() == []


async def test_the_heartbeat_never_fires_the_token_for_pause(
    engine: AsyncEngine,
    make_task,  # type: ignore[no-untyped-def]
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#103: the heartbeat reads the pause flag (``task_pause_pending``, once per step attempt) and never
    fires the step's token for it; the pause lands at the next boundary."""
    task_id = await make_task("queued")
    renew = engine_module.renew_lease_flags
    flagged_renewals = 0
    enough = asyncio.Event()

    async def counting(*args: Any, **kwargs: Any) -> Any:
        nonlocal flagged_renewals
        flags = await renew(*args, **kwargs)
        if flags.pause_requested:
            flagged_renewals += 1
            if flagged_renewals >= 3:
                enough.set()
        return flags

    monkeypatch.setattr(engine_module, "renew_lease_flags", counting)
    seen: dict[str, bool] = {}

    with capture_logs() as logs:

        async def flags_and_waits(ctx: StepContext) -> StepResult:
            await set_pause_flag(engine, task_id)
            await wait_for_log(logs, "task_pause_pending")
            await asyncio.wait_for(enough.wait(), timeout=5)
            seen["cancelled"] = ctx.cancel.cancelled
            return StepResult.done()

        steps = Steps(implement=flags_and_waits)
        outcome = await run(
            make_engine(engine, RecordingBus(), steps.registry("implement"), heartbeat_s=0.1), task_id
        )

    assert seen == {"cancelled": False}
    assert steps.calls[0].cancel.cancelled is False
    assert flagged_renewals >= 3
    pending = named(logs, "task_pause_pending")
    assert [(line["task_id"], line["step"]) for line in pending] == [(str(task_id), "implement")]
    assert set(pending[0]) <= {"event", "log_level", "task_id", "step"}
    assert named(logs, "task_cancel_signalled") == []
    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, ["implement"], "paused")
    await assert_paused(engine, task_id)
    assert other_tasks() == []


async def test_a_draft_never_reads_pause(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """F9: only a status in ``PAUSABLE`` reads the flag. A flagged ``draft`` (set by SQL: the API refuses
    it) runs its whole pipeline and keeps the flag."""
    task_id = await make_task("draft")
    await set_pause_flag(engine, task_id)
    steps = Steps()

    with capture_logs() as logs:
        outcome = await run(make_engine(engine, RecordingBus(), steps.registry(*PLANNING)), task_id)

    assert outcome == EngineOutcome(ClaimResult.ACQUIRED, list(PLANNING), "pipeline_exhausted")
    assert steps.names == list(PLANNING)
    after = await row(engine, task_id)
    assert (after.status, after.lease_owner) == ("draft", None)
    assert await pause_flag(engine, task_id) is True
    assert named(logs, "task_paused") == []
    assert other_tasks() == []
