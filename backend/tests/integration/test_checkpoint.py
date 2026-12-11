"""Per-key checkpoint writes (spec WP-3.2 §14 #45, WP-3.2f2): dispatch stamp and per-step/key resets."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.db import make_sessionmaker
from app.core.security import hash_password
from app.models.identity import User
from app.models.projects import Project
from app.models.tasks import Task
from app.workflow.checkpoint import drop_completed_steps, stamp_dispatch
from app.workflow.dispatch import redispatch_orphans
from tests.conftest import reset_data
from tests.task_control_fakes import RecordingDispatcher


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

    async def create(checkpoint: dict[str, Any], status: str = "queued") -> uuid.UUID:
        async with make_sessionmaker(engine)() as session:
            task = Task(
                project_id=project_id,
                title="t",
                prompt="p",
                workflow_type="create",
                created_by=owner_id,
                checkpoint=checkpoint,
            )
            session.add(task)
            await session.flush()
            await session.execute(text("SELECT set_config('kk.status_writer', 'transition', true)"))
            await session.execute(
                text("UPDATE tasks SET status = :s WHERE id = :id"), {"s": status, "id": task.id}
            )
            await session.commit()
            return task.id

    return create


async def checkpoint_of(engine: AsyncEngine, task_id: uuid.UUID) -> dict[str, Any]:
    async with engine.connect() as conn:
        row = await conn.execute(text("SELECT checkpoint FROM tasks WHERE id = :i"), {"i": task_id})
        return row.scalar_one()


async def drop(
    engine: AsyncEngine, task_id: uuid.UUID, steps: tuple[str, ...], keys: tuple[str, ...] = ()
) -> None:
    async with make_sessionmaker(engine)() as session:
        await drop_completed_steps(session, task_id, steps, keys=keys)
        await session.commit()


async def stamp(engine: AsyncEngine, task_id: uuid.UUID, *, reset_planning: bool) -> None:
    async with make_sessionmaker(engine)() as session:
        await stamp_dispatch(session, task_id, reset_planning=reset_planning)
        await session.commit()


async def db_clock(engine: AsyncEngine) -> datetime:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT clock_timestamp()"))).scalar_one()


async def test_drop_completed_steps_removes_only_the_named_steps(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """Pins ``jsonb - text[]`` on PostgreSQL 16: every named element goes, the rest of the array stays."""
    dispatch = {"at": "2026-12-11T00:00:00+00:00", "count": 2}
    task_id = await make_task(
        {
            "completed_steps": ["intake", "context", "plan", "implement"],
            "user_set": ["title"],
            "dispatch": dispatch,
        }
    )
    await drop(engine, task_id, ("intake", "context", "plan"))
    checkpoint = await checkpoint_of(engine, task_id)
    assert checkpoint["completed_steps"] == ["implement"]
    assert checkpoint["user_set"] == ["title"]
    assert checkpoint["dispatch"] == dispatch


async def test_drop_completed_steps_drops_the_named_keys(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task(
        {
            "completed_steps": ["plan"],
            "plan": {"steps": []},
            "plan_approved": True,
            "clarification_questions": ["q"],
            "user_set": ["title"],
        }
    )
    await drop(
        engine,
        task_id,
        ("plan",),
        ("plan", "plan_approved", "clarification_questions", "never_there"),
    )
    assert await checkpoint_of(engine, task_id) == {"completed_steps": [], "user_set": ["title"]}


async def test_drop_completed_steps_on_an_empty_checkpoint(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task({})
    await drop(engine, task_id, ("plan",))
    assert await checkpoint_of(engine, task_id) == {"completed_steps": []}


# The keys around ``dispatch`` that a stamp must leave as they are (ledger T2): other writers own them.
OTHER_KEYS = {"user_set": ["title"], "completed_steps": ["intake"], "plan": {"steps": []}}


async def test_stamp_dispatch_uses_the_db_clock(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """Only ``dispatch.at`` changes: ``count``, ``planning_attempts`` and the other keys stay."""
    task_id = await make_task(
        {**OTHER_KEYS, "dispatch": {"at": "2000-01-01T00:00:00+00:00", "count": 2, "planning_attempts": 3}}
    )
    before = await db_clock(engine)
    await stamp(engine, task_id, reset_planning=False)
    after = await db_clock(engine)
    checkpoint = await checkpoint_of(engine, task_id)
    dispatch = checkpoint.pop("dispatch")
    assert before <= datetime.fromisoformat(dispatch["at"]) <= after
    assert (dispatch["count"], dispatch["planning_attempts"]) == (2, 3)
    assert checkpoint == OTHER_KEYS


async def test_stamp_dispatch_resets_planning_attempts(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """The reset zeroes ``planning_attempts`` only: ``count`` and the other keys stay."""
    task_id = await make_task(
        {**OTHER_KEYS, "dispatch": {"at": "2000-01-01T00:00:00+00:00", "count": 2, "planning_attempts": 3}}
    )
    await stamp(engine, task_id, reset_planning=True)
    checkpoint = await checkpoint_of(engine, task_id)
    dispatch = checkpoint.pop("dispatch")
    assert (dispatch["planning_attempts"], dispatch["count"]) == (0, 2)
    assert checkpoint == OTHER_KEYS


async def test_stamp_dispatch_creates_a_missing_dispatch(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    task_id = await make_task({})
    await stamp(engine, task_id, reset_planning=False)
    checkpoint = await checkpoint_of(engine, task_id)
    assert list(checkpoint) == ["dispatch"]
    assert list(checkpoint["dispatch"]) == ["at"]
    datetime.fromisoformat(checkpoint["dispatch"]["at"])


async def test_a_stamped_task_is_found_by_the_sweep(engine: AsyncEngine, make_task) -> None:  # type: ignore[no-untyped-def]
    """R-T4c: a queued task with no lease is only swept once ``dispatch.at`` exists."""
    task_id = await make_task({})
    dispatcher = RecordingDispatcher()
    sessions = make_sessionmaker(engine)
    await redispatch_orphans(sessions, dispatcher, max_active=100, grace_s=0)
    assert dispatcher.sent == []
    await stamp(engine, task_id, reset_planning=False)
    await redispatch_orphans(sessions, dispatcher, max_active=100, grace_s=0)
    assert dispatcher.sent == [task_id]
