"""Task lease (ARCHITECTURE §5.3, NFR-05): one execution per task, MAX_ACTIVE_TASKS enforced at claim."""

from __future__ import annotations

import asyncio
import time
import uuid

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from structlog.testing import capture_logs

from app.core.db import bound_transaction, make_sessionmaker
from app.core.security import hash_password
from app.models.identity import User
from app.models.projects import Project
from app.models.tasks import Task
from app.workflow.lease import (
    ClaimResult,
    LeaseFlags,
    LeaseGuard,
    LeaseLost,
    _is_lock_timeout,
    claim_lease,
    clear_lease,
    release_lease,
    renew_lease,
    renew_lease_flags,
    revoke_lease_owner,
)
from tests.conftest import reset_data


@pytest.fixture
async def task_ids(engine: AsyncEngine) -> list[uuid.UUID]:
    await reset_data(engine)
    async with make_sessionmaker(engine)() as session:
        owner = User(email="owner@example.test", display_name="O", password_hash=hash_password("x" * 12))
        session.add(owner)
        await session.flush()
        project = Project(owner_id=owner.id, name="P", slug="p", workspace_ref="p")
        session.add(project)
        await session.flush()
        tasks = [
            Task(
                project_id=project.id, title=f"t{i}", prompt="p", workflow_type="create", created_by=owner.id
            )
            for i in range(3)
        ]
        session.add_all(tasks)
        await session.commit()
        ids = [t.id for t in tasks]
    for task_id in ids:
        await set_status(engine, task_id, "queued")  # only queued tasks are claimable
    return ids


async def claim(engine: AsyncEngine, task_id: uuid.UUID, worker: str, max_active: int = 2) -> ClaimResult:
    async with make_sessionmaker(engine)() as session:
        result = await claim_lease(session, task_id, worker, max_active=max_active)
        await session.commit()
        return result


async def set_status(engine: AsyncEngine, task_id: uuid.UUID, status: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("SELECT set_config('kk.status_writer', 'transition', true)"))
        await conn.execute(text("UPDATE tasks SET status = :s WHERE id = :id"), {"s": status, "id": task_id})


async def owner_of(session: AsyncSession, task_id: uuid.UUID) -> str | None:
    return await session.scalar(
        select(Task.lease_owner).where(Task.id == task_id).execution_options(populate_existing=True)
    )


async def test_claim_blocks_others_while_live(
    engine: AsyncEngine, session: AsyncSession, task_ids: list[uuid.UUID]
) -> None:
    assert await claim(engine, task_ids[0], "w1") is ClaimResult.ACQUIRED
    assert await claim(engine, task_ids[0], "w2") is ClaimResult.HELD
    assert await owner_of(session, task_ids[0]) == "w1"


async def test_expired_lease_can_be_claimed(
    engine: AsyncEngine, session: AsyncSession, task_ids: list[uuid.UUID]
) -> None:
    await claim(engine, task_ids[0], "w1")
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE tasks SET lease_expires_at = now() - interval '1 second'"))
    assert await claim(engine, task_ids[0], "w2") is ClaimResult.ACQUIRED
    assert await owner_of(session, task_ids[0]) == "w2"


async def test_renew_and_release_only_by_owner(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    await claim(engine, task_ids[0], "w1")
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        with pytest.raises(LeaseLost):
            await renew_lease(session, task_ids[0], "w2")
        await renew_lease(session, task_ids[0], "w1")
        assert await release_lease(session, task_ids[0], "w2") is False
        await session.commit()
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE tasks SET lease_expires_at = now() - interval '1 second'"))
    async with sessions() as session:
        with pytest.raises(LeaseLost):  # a lost lease cannot be revived
            await renew_lease(session, task_ids[0], "w1")
        assert await release_lease(session, task_ids[0], "w1") is True
        await session.commit()
        task = await session.get(Task, task_ids[0])
        assert task is not None and task.lease_owner is None and task.lease_expires_at is None


async def test_parallel_claims_one_winner(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    results = await asyncio.gather(*(claim(engine, task_ids[0], f"w{i}") for i in range(6)))
    assert sorted(r.value for r in results) == ["acquired"] + ["held"] * 5


async def test_max_active_holds_under_parallel_claims(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    """Deterministic overlap: B claims while A's claim is uncommitted; B must wait for A, then see it."""
    async with make_sessionmaker(engine)() as first:
        assert await claim_lease(first, task_ids[0], "w1", max_active=1) is ClaimResult.ACQUIRED
        second = asyncio.create_task(claim(engine, task_ids[1], "w2", max_active=1))
        await asyncio.sleep(0.3)
        assert not second.done()  # serialised behind the first claim
        await first.commit()
    assert await second is ClaimResult.AT_CAPACITY


async def test_worker_id_is_validated(session: AsyncSession, task_ids: list[uuid.UUID]) -> None:
    with pytest.raises(ValueError, match="worker"):
        await claim_lease(session, task_ids[0], "", max_active=2)
    with pytest.raises(ValueError, match="worker"):
        await claim_lease(session, task_ids[0], "w" * 121, max_active=2)


@pytest.mark.parametrize("status", ["draft", "running", "completed", "cancelled", "interrupted"])
async def test_only_queued_tasks_are_claimable(
    engine: AsyncEngine, task_ids: list[uuid.UUID], status: str
) -> None:
    """A late duplicate delivery must not re-run a finished task (review WP-1.1f H4)."""
    await set_status(engine, task_ids[0], status)
    assert await claim(engine, task_ids[0], "w1") is ClaimResult.NOT_CLAIMABLE


async def test_missing_task_is_reported(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    assert await claim(engine, uuid.uuid4(), "w1") is ClaimResult.NOT_FOUND


async def test_claim_gives_up_when_the_claim_lock_is_held(
    engine: AsyncEngine, task_ids: list[uuid.UUID], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.workflow import lease

    monkeypatch.setattr(lease, "CLAIM_LOCK_TIMEOUT", "200ms")
    async with make_sessionmaker(engine)() as first:
        await claim_lease(first, task_ids[0], "w1", max_active=5)  # holds the claim lock, uncommitted
        result = await asyncio.wait_for(claim(engine, task_ids[1], "w2", max_active=5), timeout=5)
        await first.rollback()
    assert result is ClaimResult.BUSY


async def claim_with(
    engine: AsyncEngine, task_id: uuid.UUID, worker: str, claimable: frozenset[str], max_active: int = 2
) -> ClaimResult:
    async with make_sessionmaker(engine)() as session:
        result = await claim_lease(session, task_id, worker, max_active=max_active, claimable=claimable)
        await session.commit()
        return result


async def test_claim_draft_when_allowed(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    await set_status(engine, task_ids[0], "draft")
    result = await claim_with(engine, task_ids[0], "w1", frozenset({"draft", "queued"}))
    assert result is ClaimResult.ACQUIRED


async def test_claim_draft_refused_by_default(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    await set_status(engine, task_ids[0], "draft")
    assert await claim(engine, task_ids[0], "w1") is ClaimResult.NOT_CLAIMABLE


async def test_capacity_counts_draft_leases(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    both = frozenset({"draft", "queued"})
    await set_status(engine, task_ids[0], "draft")
    await set_status(engine, task_ids[1], "draft")
    assert await claim_with(engine, task_ids[0], "w1", both, max_active=1) is ClaimResult.ACQUIRED
    assert await claim_with(engine, task_ids[1], "w2", both, max_active=1) is ClaimResult.AT_CAPACITY


async def test_lock_timeout_on_the_claim_update_is_busy(
    engine: AsyncEngine, task_ids: list[uuid.UUID]
) -> None:
    async with engine.connect() as holder:
        await holder.execute(text("SELECT id FROM tasks WHERE id = :id FOR UPDATE"), {"id": task_ids[0]})
        async with make_sessionmaker(engine)() as session:
            await bound_transaction(session)  # as the engine does; the claim UPDATE inherits LOCK_TIMEOUT
            await session.execute(select(func.set_config("lock_timeout", "200ms", True)))
            started_at = time.monotonic()
            result = await claim_lease(session, task_ids[0], "w1", max_active=2)
            # The savepoint kept the caller's transaction usable.
            assert await session.scalar(select(func.count()).select_from(Task)) == 3
            await session.rollback()
        await holder.rollback()
    assert result is ClaimResult.BUSY
    assert time.monotonic() - started_at < 3


def test_is_lock_timeout_tells_55p03_from_a_statement_timeout() -> None:
    def error(sqlstate: str, text_: str) -> DBAPIError:
        orig = Exception(text_)
        orig.sqlstate = sqlstate  # type: ignore[attr-defined]
        return DBAPIError("SELECT 1", None, orig)

    assert _is_lock_timeout(error("55P03", "x"))
    assert not _is_lock_timeout(error("57014", "canceling statement due to statement timeout"))
    assert not _is_lock_timeout(error("23505", "duplicate"))
    # The message alone never makes a BUSY: only the sqlstate does (review L1).
    assert not _is_lock_timeout(error("40001", "canceling statement due to lock timeout"))


async def test_a_revoked_owner_cannot_renew_and_its_lease_is_left_to_lapse(
    engine: AsyncEngine, task_ids: list[uuid.UUID]
) -> None:
    await claim(engine, task_ids[0], "w1")
    await claim(engine, task_ids[1], "w2")
    sessions = make_sessionmaker(engine)

    async def expiry(task_id: uuid.UUID) -> object:
        async with engine.connect() as conn:
            return await conn.scalar(
                text("SELECT lease_expires_at FROM tasks WHERE id = :id"), {"id": task_id}
            )

    before = await expiry(task_ids[0])
    updates: list[str] = []

    def count(conn, cursor, statement, *args):  # type: ignore[no-untyped-def]
        if statement.lstrip().upper().startswith("UPDATE TASKS"):
            updates.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", count)
    try:
        revoke_lease_owner("w1")
        async with sessions() as session:
            with pytest.raises(LeaseLost):
                await renew_lease(session, task_ids[0], "w1")
            with pytest.raises(LeaseLost):
                await LeaseGuard(task_ids[0], "w1").hold(session)
            await session.rollback()
        assert updates == []  # no SQL at all for the revoked owner
        async with sessions() as session:
            await renew_lease(session, task_ids[1], "w2")  # another owner is untouched
            await session.commit()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", count)
    assert await expiry(task_ids[0]) == before
    assert len(updates) == 1


async def test_the_lease_messages_and_logs_carry_the_task_id_and_never_the_owner(
    engine: AsyncEngine, task_ids: list[uuid.UUID]
) -> None:
    """AG-13 INFO-3: the owner is not logged and not copied into an exception text (the runtime copies
    ``str(LeaseLost)`` into its own error)."""
    owner, intruder = "w-owner-secret", "w-intruder-secret"
    await claim(engine, task_ids[0], owner)
    with capture_logs() as logs:
        async with make_sessionmaker(engine)() as session:
            with pytest.raises(LeaseLost) as caught:
                await renew_lease(session, task_ids[0], intruder)
            assert await release_lease(session, task_ids[0], intruder) is False
            await session.rollback()
    assert str(task_ids[0]) in str(caught.value)
    assert intruder not in str(caught.value)
    released = [e for e in logs if e["event"] == "lease_release_not_owner"]
    assert [e["task_id"] for e in released] == [str(task_ids[0])]
    assert intruder not in repr(logs) and owner not in repr(logs)


async def test_renew_lease_flags_returns_the_flags(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    await claim(engine, task_ids[0], "w1")
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE tasks SET cancel_requested = true, "
                "lease_expires_at = clock_timestamp() + interval '5 seconds' WHERE id = :id"
            ),
            {"id": task_ids[0]},
        )
        before = await conn.scalar(
            text("SELECT lease_expires_at FROM tasks WHERE id = :id"), {"id": task_ids[0]}
        )
    async with make_sessionmaker(engine)() as session:
        flags = await renew_lease_flags(session, task_ids[0], "w1")
        await session.commit()
    assert flags == LeaseFlags(cancel_requested=True, pause_requested=False)
    async with engine.connect() as conn:
        after = await conn.scalar(
            text("SELECT lease_expires_at FROM tasks WHERE id = :id"), {"id": task_ids[0]}
        )
    assert after > before


async def test_renew_lease_flags_raises_like_renew_lease(
    engine: AsyncEngine, task_ids: list[uuid.UUID]
) -> None:
    await claim(engine, task_ids[0], "w1")
    await claim(engine, task_ids[1], "w2")
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        with pytest.raises(LeaseLost):  # another owner
            await renew_lease_flags(session, task_ids[0], "w-other")
        with pytest.raises(LeaseLost):  # no such row
            await renew_lease_flags(session, uuid.uuid4(), "w1")
        await session.rollback()
    async with engine.begin() as conn:
        await conn.execute(
            text("UPDATE tasks SET lease_expires_at = now() - interval '1 second' WHERE id = :id"),
            {"id": task_ids[0]},
        )
    async with sessions() as session:
        with pytest.raises(LeaseLost):  # expired
            await renew_lease_flags(session, task_ids[0], "w1")
        await session.rollback()

    statements: list[str] = []

    def record(conn, cursor, statement, *args):  # type: ignore[no-untyped-def]
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        revoke_lease_owner("w2")
        async with sessions() as session:
            with pytest.raises(LeaseLost):
                await renew_lease_flags(session, task_ids[1], "w2")
            await session.rollback()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)
    assert statements == []  # no SQL at all for the revoked owner


async def test_clear_lease_empties_both_columns(engine: AsyncEngine, task_ids: list[uuid.UUID]) -> None:
    """F11: no owner condition, so it clears the lease of any worker."""
    await claim(engine, task_ids[0], "w1")
    sessions = make_sessionmaker(engine)
    async with sessions() as session:
        await clear_lease(session, task_ids[0])
        await session.commit()
    async with sessions() as session:
        task = await session.get(Task, task_ids[0])
        assert task is not None and task.lease_owner is None and task.lease_expires_at is None
