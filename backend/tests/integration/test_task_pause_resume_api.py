"""``POST /tasks/{task_id}/pause`` (200) and ``/resume`` (202, ``meta.dispatch``) over HTTP with real
PostgreSQL (WP-3.2f2 #109, H, J, P8, P10, M2, F4, F5, F7).

The app is the real one: ``task_control_env`` is not overridden, only the dispatcher on the dependencies is a
``RecordingDispatcher``, so no test reaches the Celery queue. Tasks are created with the engine gate open and
the gate is closed right before the call that tests it."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Iterator
from typing import Any, Literal

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine

import app.core.db as db_module
from app.agents import readiness
from app.core.audit import AuditWriter
from app.core.db import make_sessionmaker
from app.core.redaction import Redactor
from app.models.audit import AuditEvent
from app.models.tasks import Task
from app.workflow.states import Actor, fail_task
from tests.integration.test_projects import (  # noqa: F401 - fixtures shared with the projects tests
    app,
    clean_state,
    headers,
    make_user,
    owner,
    owner_id,
    signed_in,
    workspace_root,
)
from tests.integration.test_task_cancel_api import csrf, one_task, place
from tests.integration.test_tasks_api import PASSWORD, make_tasks, open_gate, project, sql  # noqa: F401
from tests.task_control_fakes import RecordingDispatcher

PAUSE = "/api/v1/tasks/{}/pause"
RESUME = "/api/v1/tasks/{}/resume"
TASK = "/api/v1/tasks/{}"


@pytest.fixture(autouse=True)
def dispatcher(app: FastAPI) -> Iterator[RecordingDispatcher]:  # noqa: F811
    """The one dispatcher of the module, on the real dependencies; the old value is put back at teardown."""
    fake = RecordingDispatcher()
    previous = app.state.dependencies.dispatcher
    app.state.dependencies.dispatcher = fake
    yield fake
    app.state.dependencies.dispatcher = previous


def close_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(readiness, "RUNTIMES_AVAILABLE", {"agent_runtime": False, "workflow_engine": False})


async def audits(engine: AsyncEngine, task_id: str, action: str) -> list[AuditEvent]:
    async with make_sessionmaker(engine)() as session:
        return list(
            await session.scalars(
                select(AuditEvent).where(AuditEvent.resource_id == task_id, AuditEvent.action == action)
            )
        )


async def row(engine: AsyncEngine, task_id: str) -> dict[str, Any]:
    async with engine.connect() as conn:
        found = (
            await conn.execute(
                text(
                    "SELECT status, status_reason, cancel_requested, pause_requested, version "
                    "FROM tasks WHERE id = :id"
                ),
                {"id": uuid.UUID(task_id)},
            )
        ).one()
    return dict(found._mapping)


async def fail_via(
    engine: AsyncEngine, task_id: str, *, phase: Literal["draft", "running"], error_code: str
) -> None:
    """A real ``phase -> failed`` through ``fail_task``: the status event the retry route reads."""
    await place(engine, task_id, phase)
    async with make_sessionmaker(engine)() as session:
        task = await session.get(Task, uuid.UUID(task_id))
        assert task is not None
        await fail_task(
            session,
            task,
            error_code=error_code,
            message="it broke",
            actor=Actor("system", "engine"),
            audit=AuditWriter(Redactor()),
        )
        await session.commit()


def error_of(response: httpx.Response) -> dict[str, Any]:
    error: dict[str, Any] = response.json()["error"]
    return error


# --- pause ---


async def test_pause_answers_200_with_the_flag(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True)
    response = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "completed" and "dispatch" not in (body.get("meta") or {})
    assert (body["data"]["status"], body["data"]["pause_requested"]) == ("running", True)
    assert body["data"]["id"] == task_id
    assert len(await audits(engine, task_id, "task.pause_requested")) == 1


async def test_pause_without_a_live_lease_answers_paused(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", expired=True)
    response = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["status"], data["status_reason"]) == ("interrupted", "paused_by_user")
    assert data["pause_requested"] is False


@pytest.mark.parametrize(
    ("placed", "expected"),
    [
        ({"status": "queued"}, ("INVALID_TRANSITION", [{"from": "queued", "to": "interrupted"}])),
        (
            {"status": "interrupted", "status_reason": "lease_expired"},
            ("INVALID_TRANSITION", [{"from": "interrupted", "to": "interrupted"}]),
        ),
        (
            {"status": "running", "lease": True, "cancel": True},
            ("CONFLICT", [{"reason": "cancel_requested"}]),
        ),
    ],
    ids=["queued", "interrupted-lease-expired", "cancel-flagged"],
)
async def test_pause_refusals(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    placed: dict[str, Any],
    expected: tuple[str, list[dict[str, str]]],
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, **placed)
    before = await row(engine, task_id)
    response = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert response.status_code == 409, response.text
    error = error_of(response)
    assert (error["code"], error["details"]) == expected
    if expected[0] == "CONFLICT":  # P8 / M2
        assert (error["code"], error["details"][0]["reason"]) == ("CONFLICT", "cancel_requested")
    assert await row(engine, task_id) == before
    assert await audits(engine, task_id, "task.pause_requested") == []


async def test_pause_of_a_random_id_is_404(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
) -> None:
    response = await owner.post(PAUSE.format(uuid.uuid4()), headers=csrf(owner))
    assert response.status_code == 404, response.text
    assert error_of(response)["code"] == "NOT_FOUND"


async def test_pause_is_idempotent(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True)
    first = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    second = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json()["data"]["pause_requested"] is True
    assert len(await audits(engine, task_id, "task.pause_requested")) == 1
    # A task that is already paused answers 200 as well.
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    again = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert again.status_code == 200, again.text
    assert again.json()["data"]["status"] == "interrupted"


async def test_pause_ignores_a_body(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True)
    response = await owner.post(PAUSE.format(task_id), json={"x": 1}, headers=csrf(owner))
    assert response.status_code == 200, response.text


async def test_pause_is_not_gated_and_works_in_an_archived_project(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True)
    await sql(engine, "UPDATE projects SET status = 'archived'")
    close_gate(monkeypatch)
    response = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert response.status_code == 200, response.text
    assert response.json()["data"]["pause_requested"] is True


async def test_pause_of_a_locked_task_is_409_busy(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db_module, "LOCK_TIMEOUT", "200ms")
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True)
    async with engine.connect() as conn, conn.begin():
        await conn.execute(text("SELECT id FROM tasks WHERE id = :id FOR UPDATE"), {"id": uuid.UUID(task_id)})
        response = await owner.post(PAUSE.format(task_id), headers=csrf(owner))
    assert response.status_code == 409, response.text
    error = error_of(response)
    assert (error["code"], error["details"]) == ("CONFLICT", [{"reason": "busy"}])
    assert response.headers["Retry-After"] == "1"


# --- resume ---


async def test_resume_answers_202_with_meta_dispatch(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    response = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["status"] == "accepted"
    assert body["data"]["status"] == "queued" and body["data"]["id"] == task_id
    assert body["meta"]["dispatch"] == "sent"
    assert dispatcher.sent == [uuid.UUID(task_id)]


async def test_resume_is_gated_by_the_engine_flag(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    before = await row(engine, task_id)
    close_gate(monkeypatch)
    response = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert response.status_code == 503, response.text
    error = error_of(response)
    assert error["code"] == "DEPENDENCY_UNAVAILABLE"
    assert error["details"] == [{"reason": "workflow_engine_unavailable"}]
    assert await row(engine, task_id) == before
    assert dispatcher.sent == [] and await audits(engine, task_id, "task.resume_requested") == []


@pytest.mark.parametrize(
    ("placed", "expected"),
    [
        (
            {"status": "interrupted", "status_reason": "paused_by_user", "archived": True},
            ("CONFLICT", [{"reason": "project_archived"}]),
        ),
        ({"status": "queued"}, ("INVALID_TRANSITION", [{"from": "queued", "to": "queued"}])),
        (
            {"status": "interrupted", "status_reason": "validation_unavailable"},
            ("CONFLICT", [{"reason": "validation_unavailable"}]),
        ),
    ],
    ids=["archived", "queued", "validation-unavailable"],
)
async def test_resume_refusals(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
    placed: dict[str, Any],
    expected: tuple[str, list[dict[str, str]]],
) -> None:
    task_id = await one_task(owner)
    placed = dict(placed)
    if placed.pop("archived", False):
        await sql(engine, "UPDATE projects SET status = 'archived'")
    await place(engine, task_id, **placed)
    before = await row(engine, task_id)
    response = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert response.status_code == 409, response.text
    error = error_of(response)
    assert (error["code"], error["details"]) == expected
    assert await row(engine, task_id) == before
    assert dispatcher.sent == [] and await audits(engine, task_id, "task.resume_requested") == []


async def test_resume_by_a_reader_is_403(
    app: FastAPI,  # noqa: F811
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    project_id = await project(owner)
    [task_id] = await make_tasks(owner, project_id, "lanjut")
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    await make_user(engine, "rui@example.test", ("readonly", f"project:{project_id}"))
    reader = await signed_in(app, "rui@example.test", PASSWORD)
    try:
        response = await reader.post(RESUME.format(task_id), headers=csrf(reader))
        paused = await reader.post(PAUSE.format(task_id), headers=csrf(reader))
    finally:
        await reader.aclose()
    assert (response.status_code, paused.status_code) == (403, 403)
    assert error_of(response)["code"] == "FORBIDDEN"
    assert dispatcher.sent == [] and (await row(engine, task_id))["status"] == "interrupted"


async def test_resume_of_a_random_id_is_404(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
) -> None:
    response = await owner.post(RESUME.format(uuid.uuid4()), headers=csrf(owner))
    assert response.status_code == 404, response.text
    assert error_of(response)["code"] == "NOT_FOUND"


async def test_a_second_resume_is_409_without_a_second_enqueue(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    """P10: the first resume moved the task to ``queued``; a second is an edge outside RESUMABLE."""
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    first = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    second = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert (first.status_code, second.status_code) == (202, 409)
    error = error_of(second)
    assert (error["code"], error["details"]) == ("INVALID_TRANSITION", [{"from": "queued", "to": "queued"}])
    assert dispatcher.sent == [uuid.UUID(task_id)]
    assert len(await audits(engine, task_id, "task.resume_requested")) == 1


async def test_a_replayed_resume_key_answers_the_first_202(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    sent = headers(owner)
    first = await owner.post(RESUME.format(task_id), headers=sent)
    second = await owner.post(RESUME.format(task_id), headers=sent)
    assert (first.status_code, second.status_code) == (202, 202)
    assert second.json()["data"] == first.json()["data"]
    assert second.json()["meta"] == first.json()["meta"]
    assert dispatcher.sent == [uuid.UUID(task_id)]
    assert len(await audits(engine, task_id, "task.resume_requested")) == 1


async def test_two_concurrent_resumes_enqueue_once(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    first, second = await asyncio.gather(
        owner.post(RESUME.format(task_id), headers=headers(owner)),
        owner.post(RESUME.format(task_id), headers=headers(owner)),
    )
    assert {first.status_code, second.status_code} == {202, 409}, (first.text, second.text)
    # The row lock serialises them: the later one sees ``queued``, not a lost version race (backend M2).
    later = first if first.status_code == 409 else second
    assert error_of(later)["code"] == "INVALID_TRANSITION", later.text
    assert dispatcher.sent == [uuid.UUID(task_id)]
    assert len(await audits(engine, task_id, "task.resume_requested")) == 1


async def test_resume_of_a_budget_failed_task_is_accepted(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    """R-G3: a task that failed on its budget is retried like any failed task."""
    task_id = await one_task(owner)
    await fail_via(engine, task_id, phase="running", error_code="budget_exceeded")
    response = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert response.status_code == 202, response.text
    assert response.json()["data"]["status"] == "queued"
    assert dispatcher.sent == [uuid.UUID(task_id)]


async def test_a_failed_enqueue_answers_202_deferred(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
    dispatcher: RecordingDispatcher,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "interrupted", status_reason="paused_by_user")
    dispatcher._fail.add(uuid.UUID(task_id))
    response = await owner.post(RESUME.format(task_id), headers=csrf(owner))
    assert response.status_code == 202, response.text
    assert response.json()["meta"]["dispatch"] == "deferred"
    assert response.json()["data"]["status"] == "queued"
    assert "secret-host" not in response.text
    assert dispatcher.sent == []


async def test_the_task_shows_pause_requested(
    owner: httpx.AsyncClient,  # noqa: F811
    open_gate: None,  # noqa: F811
    engine: AsyncEngine,
) -> None:
    task_id = await one_task(owner)
    await place(engine, task_id, "running", lease=True, pause=True)
    shown = await owner.get(TASK.format(task_id))
    assert shown.status_code == 200, shown.text
    assert shown.json()["data"]["pause_requested"] is True
