"""Fakes shared by the task-control tests (WP-3.2f2): one dispatcher double, one definition."""

from __future__ import annotations

import asyncio
import uuid


class RecordingDispatcher:
    def __init__(
        self,
        fail: set[uuid.UUID] | None = None,
        raises: BaseException | None = None,
        delay_s: float = 0.0,
    ) -> None:
        self.sent: list[uuid.UUID] = []
        self._delay_s = delay_s
        self._fail = fail or set()
        self._raises = raises

    async def enqueue_task(self, task_id: uuid.UUID) -> None:
        if self._delay_s:
            await asyncio.sleep(self._delay_s)
        if self._raises is not None:
            raise self._raises
        if task_id in self._fail:
            raise RuntimeError("broker secret-host:6379 refused")
        self.sent.append(task_id)
