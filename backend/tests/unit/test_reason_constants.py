"""Each reason constant of the task control writers has one definition, in ``app/workflow/states.py`` (spec
WP-3.2 §16.7.6 #6, F10/D4).

Replaces ``test_one_cancel_reason`` (tests/integration/test_task_control.py), which compared the re-exports
with ``is``: CPython interns short identifier-like strings, so two separate literals passed it too. Here an
``ast.walk`` over every module of ``app/`` lists each string constant equal to one of the values, and only
``states.py`` may hold it, once; the re-exports are compared with ``==``.

Accepted limit: only a whole string constant is read. A literal assembled from pieces (``"cancel_" +
"requested"``, an f-string, ``%``, ``.format``, ``str.join``) is not reached.
"""

from __future__ import annotations

import ast
from functools import cache
from pathlib import Path

import pytest

from app.workflow import control, engine, recovery, states

APP = Path(__file__).resolve().parents[2] / "app"
REASONS = {
    "CANCEL_REASON": "cancel_requested",
    "PAUSE_REASON": "paused_by_user",
    "RESUME_REASON": "resumed_by_user",
    "VALIDATION_UNAVAILABLE": "validation_unavailable",
}


@cache
def literals() -> list[tuple[str, str]]:
    """(module relative to ``app/``, value) for every string constant equal to one of the reasons."""
    values = set(REASONS.values())
    return sorted(
        (path.relative_to(APP).as_posix(), node.value)
        for path in APP.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in values
    )


@pytest.mark.parametrize(("name", "value"), sorted(REASONS.items()))
def test_each_reason_is_defined_once_in_states(name: str, value: str) -> None:
    assert [hit for hit in literals() if hit[1] == value] == [("workflow/states.py", value)]
    assert getattr(states, name) == value


def test_the_reexports_equal_the_states_values() -> None:
    assert control.REASON == engine.CANCEL_REASON == recovery.CANCEL_REASON == states.CANCEL_REASON
    # A step writes it through the engine (spec §16.6.6 R-D3: the step packages never import states).
    assert engine.VALIDATION_UNAVAILABLE == states.VALIDATION_UNAVAILABLE
