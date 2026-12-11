"""Only ``workflow.states.transition`` emits ``task.status_changed``, and only ``app/core/events.py`` writes
``task_events`` rows (spec WP-3.2 §16.7.6 #15: AG-13 3.2f1 LOW-2, delta LOW-3).

A static scan of every module of ``app/``. ``findings(source, module)`` lists what one module breaks, with
``module`` relative to ``app/`` (``workflow/states.py``):

- E1, the type of a task event. A reference to ``emit_task_event`` is the name itself (also when a ``*``
  import brought it), a name an import binds it to (``as``), an attribute ``<x>.emit_task_event``,
  ``getattr(<x>, 'emit_task_event')`` with a name the AST spells (also built from pieces; ``getattr`` also as
  ``builtins.getattr`` or a name bound to it), and a name an assignment binds to one of these (to a fixed
  point). Each reference is called directly or bound to a plain
  name; any other use (``functools.partial``,
  an argument, a container, an attribute store) is a finding, because the type could travel with it unseen.
  The type argument of each call (position 3, or by name ``type``) is either a string constant other than
  ``task.status_changed``, or the name of a parameter of the nearest enclosing function, annotated
  ``Literal[...]`` (``typing`` or ``typing_extensions``, by name or attribute) with string constants only,
  none of them ``task.status_changed``, and never rebound in that function. Pyright checks the callers of
  such a wrapper (``ToolGateway._event``), but not a value ``cast`` into the ``Literal`` or typed ``Any``
  (accepted limits below). Anything else is a finding: a variable, an f-string, a
  concatenation, ``*args`` or ``**kwargs`` anywhere in the call, a missing type. ``task.status_changed`` is
  allowed as the type argument only in ``workflow/states.py``, inside the module-level ``def transition``.
  Ruling F6: only the type argument of an emit is restricted; a reader or filter of ``task.status_changed``
  (``TaskEvent.type == ...`` in ``services/tool_r3.py``, the audit action in ``transition``) is not a finding.
- E2: constructing ``TaskEvent(...)`` outside ``core/events.py``, by the name, an import alias, an attribute
  ``<x>.TaskEvent``, a constant ``getattr`` or a name assigned one of these.
- E3: ``insert``/``update``/``delete`` (a name, an import or assignment alias, or an attribute) of
  ``TaskEvent`` (or an alias) or of its ``__table__`` (or a name assigned it),
  ``<TaskEvent>.__table__.insert/update/delete()``, and ``bulk_insert_mappings``/``bulk_update_mappings`` of
  ``TaskEvent``, outside ``core/events.py``.

Accepted limits. The guard is a tripwire for the common forms, not a proof; these pass it unflagged (AG-13's
PoC in the 3.2f2 final review, m-2, ran the ``text(INSERT)``, ``cast``, ``__new__``, ORM attribute write and
``type(existing)`` forms):

- raw SQL on ``task_events``: ``session.execute(text("INSERT ..."))``, ``table("task_events")``, a
  ``metadata.tables`` lookup;
- a lookup whose name is computed at run time (``getattr`` with a computed name, ``operator.attrgetter``,
  ``vars()`` or ``__dict__``) or that is not ``getattr`` (``inspect.getattr_static``,
  ``object.__getattribute__``); ``importlib``;
- ``TaskEvent`` or its table passed on instead of called: ``functools.partial(TaskEvent, ...)``, a loop
  variable bound to it (``for model in (TaskEvent,): delete(model)``);
- a ``task.status_changed`` message published on the bus (``bus.publish``) with no row behind it;
- a value ``cast`` into the ``Literal`` of a wrapper (``cast(Literal['task.log'], 'task.status_changed')``):
  pyright accepts the cast, so the wrapper's callers are not checked against it;
- ``TaskEvent.__new__(TaskEvent)`` and then ``session.add``;
- an ORM attribute write on a loaded event (``event.type = ...``, ``event.payload = ...``), flushed as an
  UPDATE;
- the mapper class reached through an instance: ``type(existing)(...)``.

Only server code can use these forms: no tool, LLM or user path writes ``task_events``. The real control is
code review and the append-only trigger on ``task_events`` owed in 3.2g (R-W4), whose deadline holds: since
3.2f2 the status history decides the retry route.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.static_scan import bindings, bound, string_value

APP = Path(__file__).resolve().parents[2] / "app"
EMITTER = "emit_task_event"
STATUS_EVENT = "task.status_changed"
STATES = "workflow/states.py"
STATUS_EMITTER = "transition"
EVENTS = "core/events.py"
MODEL = "TaskEvent"
DML = ("insert", "update", "delete")
BULK_WRITERS = frozenset({"bulk_insert_mappings", "bulk_update_mappings"})
TYPE_POSITION = 3  # emit_task_event(db, bus, task_id, type, payload, *, redactor, ephemeral)
TYPING_MODULES = frozenset({"typing", "typing_extensions"})
Function = ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
Parents = dict[int, ast.AST]


def _imported(tree: ast.Module, name: str) -> set[str]:
    """``name`` and each name a ``from ... import name as ...`` binds it to (from any module)."""
    return {name} | {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
        if alias.name == name
    }


def getattrs(tree: ast.Module) -> set[str]:
    """``getattr`` and each name bound to it: an import ``as``, ``g = getattr``, ``g = builtins.getattr``."""
    return _closure(
        tree,
        _imported(tree, "getattr"),
        lambda value, known: (
            (isinstance(value, ast.Name) and value.id in known)
            or (isinstance(value, ast.Attribute) and value.attr == "getattr")
        ),
    )


def is_getattr_of(node: ast.AST, name: str, lookups: set[str]) -> bool:
    """``getattr(<x>, 'name')`` (``getattr`` by one of ``lookups`` or an attribute ``<x>.getattr``), with the
    name spelled in the AST (also built from pieces)."""
    return (
        isinstance(node, ast.Call)
        and (
            (isinstance(node.func, ast.Name) and node.func.id in lookups)
            or (isinstance(node.func, ast.Attribute) and node.func.attr == "getattr")
        )
        and len(node.args) >= 2
        and string_value(node.args[1]) == name
    )


def refers(node: ast.AST, name: str, names: set[str], lookups: set[str]) -> bool:
    """Whether ``node`` reaches the module attribute ``name``: one of ``names``, ``<x>.name`` or a getattr."""
    return (
        (isinstance(node, ast.Name) and node.id in names)
        or (isinstance(node, ast.Attribute) and node.attr == name)
        or is_getattr_of(node, name, lookups)
    )


def aliases(tree: ast.Module, name: str, lookups: set[str]) -> set[str]:
    """``name``, each name an import binds it to, and each name an assignment binds to a reference of it."""
    return _closure(tree, _imported(tree, name), lambda value, known: refers(value, name, known, lookups))


def _closure(tree: ast.Module, names: set[str], matches: Callable[[ast.expr, set[str]], bool]) -> set[str]:
    """``names`` and every name an assignment binds to a value ``matches`` accepts, to a fixed point."""
    pairs = bindings(tree)
    while True:
        more = {n for targets, value in pairs if matches(value, names) for t in targets for n in bound(t)}
        if more <= names:
            return names
        names = names | more


def _parents(tree: ast.Module) -> Parents:
    return {id(child): parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}


def _functions(node: ast.AST, parents: Parents) -> list[ast.AST]:
    """The functions that enclose ``node``, nearest first."""
    chain: list[ast.AST] = []
    current = parents.get(id(node))
    while current is not None:
        if isinstance(current, Function):
            chain.append(current)
        current = parents.get(id(current))
    return chain


def _in_transition(chain: list[ast.AST], parents: Parents) -> bool:
    """Inside the module-level ``def transition`` (also in a function nested in it); not a method."""
    outermost = chain[-1] if chain else None
    return (
        isinstance(outermost, ast.FunctionDef | ast.AsyncFunctionDef)
        and outermost.name == STATUS_EMITTER
        and isinstance(parents.get(id(outermost)), ast.Module)
    )


def _literal_members(annotation: ast.expr | None, tree: ast.Module) -> list[object] | None:
    """The members of a ``Literal[...]`` annotation spelled as constants; None when it is not one."""
    literal_names = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module in TYPING_MODULES
        for alias in node.names
        if alias.name == "Literal"
    }
    typing_names = {
        alias.asname or alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name in TYPING_MODULES
    }
    if not isinstance(annotation, ast.Subscript):
        return None
    head = annotation.value
    if not (
        (isinstance(head, ast.Name) and head.id in literal_names)
        or (
            isinstance(head, ast.Attribute)
            and head.attr == "Literal"
            and isinstance(head.value, ast.Name)
            and head.value.id in typing_names
        )
    ):
        return None
    members = annotation.slice.elts if isinstance(annotation.slice, ast.Tuple) else [annotation.slice]
    if not all(isinstance(m, ast.Constant) and isinstance(m.value, str) for m in members):
        return None
    return [m.value for m in members if isinstance(m, ast.Constant)]


def _rebinds(function: ast.AST, name: str) -> bool:
    return any(
        (isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Store | ast.Del))
        or (isinstance(node, ast.MatchAs | ast.MatchStar) and node.name == name)
        for node in ast.walk(function)
    )


def _is_literal_parameter(name: str, function: ast.AST, tree: ast.Module) -> bool:
    if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
        return False
    arguments = function.args
    parameter = next(
        (p for p in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs) if p.arg == name), None
    )
    if parameter is None:
        return False
    members = _literal_members(parameter.annotation, tree)
    return members is not None and STATUS_EVENT not in members and not _rebinds(function, name)


def _type_problem(call: ast.Call, module: str, tree: ast.Module, parents: Parents) -> str | None:
    """Why the type argument of an emit call breaks E1; None when it is allowed."""
    chain = _functions(call, parents)
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return "emit_task_event called with unpacked arguments"
    if len(call.args) > TYPE_POSITION:
        kind: ast.expr | None = call.args[TYPE_POSITION]
    else:
        kind = next((k.value for k in call.keywords if k.arg == "type"), None)
    if kind is None:
        return "emit_task_event called without a type"
    if isinstance(kind, ast.Constant) and isinstance(kind.value, str):
        if kind.value != STATUS_EVENT or (module == STATES and _in_transition(chain, parents)):
            return None
        return "task.status_changed emitted outside workflow.states.transition"
    if isinstance(kind, ast.Name) and chain and _is_literal_parameter(kind.id, chain[0], tree):
        return None
    return "emit_task_event type is neither a string constant nor a Literal parameter"


def _is_plain_alias(node: ast.AST, parent: ast.AST | None) -> bool:
    """``name = <reference>`` (also annotated or a walrus) with plain names as targets."""
    if isinstance(parent, ast.Assign):
        targets: list[ast.expr] = parent.targets
    elif isinstance(parent, ast.AnnAssign | ast.NamedExpr):
        targets = [parent.target]
    else:
        return False
    return parent.value is node and all(isinstance(t, ast.Name) for t in targets)


def _emit_findings(tree: ast.Module, module: str, parents: Parents, lookups: set[str]) -> list[str]:
    emitters = aliases(tree, EMITTER, lookups)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
            continue
        if not refers(node, EMITTER, emitters, lookups):
            continue
        parent = parents.get(id(node))
        if isinstance(parent, ast.Call) and parent.func is node:
            problem = _type_problem(parent, module, tree, parents)
        elif _is_plain_alias(node, parent):
            problem = None  # its calls are checked as the name's
        else:
            problem = "emit_task_event used other than by a call or a plain alias"
        if problem is not None:
            found.append(f"{module}:{getattr(node, 'lineno', 0)}: {problem}")
    return found


def _row_findings(tree: ast.Module, module: str, lookups: set[str]) -> list[str]:
    models = aliases(tree, MODEL, lookups)

    def is_model(node: ast.AST) -> bool:
        return refers(node, MODEL, models, lookups)

    def is_table_of_model(node: ast.AST, known: set[str]) -> bool:
        return (isinstance(node, ast.Attribute) and node.attr == "__table__" and is_model(node.value)) or (
            isinstance(node, ast.Name) and node.id in known
        )

    tables = _closure(tree, set(), is_table_of_model)
    dml = {name: aliases(tree, name, lookups) for name in DML}
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        targets = [*node.args, *(k.value for k in node.keywords)]
        if is_model(node.func):
            found.append(f"{module}:{node.lineno}: TaskEvent constructed outside core/events.py")
        elif any(refers(node.func, name, names, lookups) for name, names in dml.items()) and any(
            is_model(t) or is_table_of_model(t, tables) for t in targets
        ):
            found.append(f"{module}:{node.lineno}: insert/update/delete of TaskEvent outside core/events.py")
        elif (
            isinstance(node.func, ast.Attribute)
            and node.func.attr in DML
            and is_table_of_model(node.func.value, tables)
        ):
            found.append(f"{module}:{node.lineno}: TaskEvent.__table__ written outside core/events.py")
        elif (
            isinstance(node.func, ast.Attribute)
            and node.func.attr in BULK_WRITERS
            and any(is_model(t) for t in targets)
        ):
            found.append(f"{module}:{node.lineno}: TaskEvent bulk write outside core/events.py")
    return found


def findings(source: str, module: str) -> list[str]:
    """What ``source``, the module ``module`` (relative to ``app/``), breaks of E1, E2 and E3."""
    tree = ast.parse(source)
    lookups = getattrs(tree)
    found = _emit_findings(tree, module, _parents(tree), lookups)
    if module != EVENTS:
        found += _row_findings(tree, module, lookups)
    return found


EMIT = "from app.core.events import emit_task_event\n"
LITERAL = "from typing import Literal\n"
MODEL_IMPORT = "from app.models.tasks import TaskEvent\n"


def _indented(source: str) -> str:
    return "".join(f"    {line}\n" for line in source.splitlines())


def _in_function(body: str, signature: str = "f(db, t, r)") -> str:
    return f"async def {signature}:\n" + _indented(body)


STATUS_CALL = "await emit_task_event(db, None, t, 'task.status_changed', {}, redactor=r)"
FLAGGED = [
    pytest.param(EMIT + _in_function(STATUS_CALL), "services/x.py", id="status-event-outside-states"),
    pytest.param(
        "from app.core.events import emit_task_event as emit\n"
        + _in_function("await emit(db, None, t, 'task.status_changed', {}, redactor=r)"),
        "services/x.py",
        id="import-alias",
    ),
    pytest.param(
        "from app.core import events\n"
        + _in_function("await events.emit_task_event(db, None, t, 'task.status_changed', {}, redactor=r)"),
        "services/x.py",
        id="attribute",
    ),
    pytest.param(
        "from app.core import events\nemit = events.emit_task_event\n"
        + _in_function("await emit(db, None, t, 'task.status_changed', {}, redactor=r)"),
        "services/x.py",
        id="assigned-attribute",
    ),
    pytest.param(
        EMIT
        + "first = emit_task_event\nsecond = first\n"
        + _in_function("await second(db, None, t, 'task.status_changed', {}, redactor=r)"),
        "services/x.py",
        id="alias-chain",
    ),
    pytest.param(
        "from app.core import events\n"
        + _in_function(
            "await getattr(events, 'emit_task_event')(db, None, t, 'task.status_changed', {}, redactor=r)"
        ),
        "services/x.py",
        id="constant-getattr",
    ),
    pytest.param(
        "import builtins\nfrom app.core import events\n"
        + _in_function(
            "await builtins.getattr(events, 'emit_' + 'task_event')"
            "(db, None, t, 'task.status_changed', {}, redactor=r)"
        ),
        "services/x.py",
        id="builtins-getattr-of-a-built-name",
    ),
    pytest.param(
        "from app.core import events\nlookup = getattr\nemit = lookup(events, 'emit_task_event')\n"
        + _in_function("await emit(db, None, t, 'task.status_changed', {}, redactor=r)"),
        "services/x.py",
        id="getattr-alias",
    ),
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, type='task.status_changed', payload={})"),
        "services/x.py",
        id="type-by-name",
    ),
    pytest.param(
        EMIT + _in_function("kind = 'task.log'\nawait emit_task_event(db, None, t, kind, {}, redactor=r)"),
        "services/x.py",
        id="variable",
    ),
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, kind, {}, redactor=r)", "f(db, t, r, kind)"),
        "services/x.py",
        id="unannotated-parameter",
    ),
    pytest.param(
        EMIT
        + _in_function("await emit_task_event(db, None, t, kind, {}, redactor=r)", "f(db, t, r, kind: str)"),
        "tools/gateway.py",
        id="str-parameter",
    ),
    pytest.param(
        EMIT
        + LITERAL
        + _in_function(
            "await emit_task_event(db, None, t, kind, {}, redactor=r)",
            "f(db, t, r, kind: Literal['task.log', 'task.status_changed'])",
        ),
        "services/x.py",
        id="literal-with-the-status-event",
    ),
    pytest.param(
        EMIT
        + LITERAL
        + "STATUS = 'task.status_changed'\n"
        + _in_function(
            "await emit_task_event(db, None, t, kind, {}, redactor=r)", "f(db, t, r, kind: Literal[STATUS])"
        ),
        "services/x.py",
        id="literal-member-not-a-constant",
    ),
    pytest.param(
        EMIT
        + "from app.lib import Literal\n"
        + _in_function(
            "await emit_task_event(db, None, t, kind, {}, redactor=r)",
            "f(db, t, r, kind: Literal['task.log'])",
        ),
        "services/x.py",
        id="literal-not-from-typing",
    ),
    pytest.param(
        EMIT
        + LITERAL
        + _in_function(
            "kind = 'task.status_changed'\nawait emit_task_event(db, None, t, kind, {}, redactor=r)",
            "f(db, t, r, kind: Literal['task.log'])",
        ),
        "services/x.py",
        id="literal-parameter-rebound",
    ),
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, f'task.{x}', {}, redactor=r)"),
        "services/x.py",
        id="f-string",
    ),
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, 'task.' + 'status_changed', {}, redactor=r)"),
        "services/x.py",
        id="concatenation",
    ),
    pytest.param(EMIT + _in_function("await emit_task_event(*args)"), "services/x.py", id="star-args"),
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, 'task.log', {}, **more)"),
        "services/x.py",
        id="double-star-args",
    ),
    pytest.param(EMIT + _in_function("await emit_task_event(db, None, t)"), "services/x.py", id="no-type"),
    pytest.param(
        "import functools\n"
        + EMIT
        + "emit = functools.partial(emit_task_event, None, None, None, 'task.log')\n",
        "services/x.py",
        id="partial",
    ),
    pytest.param(
        EMIT + _in_function(STATUS_CALL, "fail_task(db, t, r)"), STATES, id="status-event-outside-transition"
    ),
    pytest.param(
        EMIT + "class Machine:\n" + _indented(_in_function(STATUS_CALL, "transition(db, t, r)")),
        STATES,
        id="status-event-in-a-method-named-transition",
    ),
    pytest.param(
        MODEL_IMPORT + "TaskEvent(task_id=t, seq=1, type='x', payload={})\n", "services/x.py", id="model"
    ),
    pytest.param(
        "from app.models.tasks import TaskEvent as Row\nRow(task_id=t, seq=1, type='x', payload={})\n",
        "services/x.py",
        id="model-import-alias",
    ),
    pytest.param(
        "from app.models import tasks\ntasks.TaskEvent(task_id=t, seq=1, type='x', payload={})\n",
        "services/x.py",
        id="model-attribute",
    ),
    pytest.param(
        MODEL_IMPORT + "Row = TaskEvent\nRow(task_id=t, seq=1, type='x', payload={})\n",
        "services/x.py",
        id="model-assigned",
    ),
    pytest.param(
        "from builtins import getattr as lookup\nfrom app.models import tasks\n"
        "lookup(tasks, 'TaskEvent')(task_id=t, seq=1, type='x', payload={})\n",
        "services/x.py",
        id="model-by-an-imported-getattr-alias",
    ),
    pytest.param(
        "from sqlalchemy import insert\n" + MODEL_IMPORT + "insert(TaskEvent)\n", "services/x.py", id="insert"
    ),
    pytest.param(
        "from sqlalchemy import update\n" + MODEL_IMPORT + "update(TaskEvent)\n", "services/x.py", id="update"
    ),
    pytest.param(
        "from sqlalchemy import delete\n" + MODEL_IMPORT + "delete(TaskEvent)\n", "services/x.py", id="delete"
    ),
    pytest.param(
        "import sqlalchemy as sa\n" + MODEL_IMPORT + "sa.delete(TaskEvent)\n",
        "services/x.py",
        id="dml-attribute",
    ),
    pytest.param(
        "from sqlalchemy.dialects.postgresql import insert as upsert\n"
        + MODEL_IMPORT
        + "upsert(TaskEvent)\n",
        "services/x.py",
        id="dml-import-alias",
    ),
    pytest.param(
        "from sqlalchemy import delete\nfrom app.models.tasks import TaskEvent as Row\ndelete(Row)\n",
        "services/x.py",
        id="dml-of-a-model-alias",
    ),
    pytest.param(
        "from sqlalchemy import insert\n" + MODEL_IMPORT + "insert(TaskEvent.__table__)\n",
        "services/x.py",
        id="dml-of-the-table",
    ),
    pytest.param(
        "from sqlalchemy import delete\n" + MODEL_IMPORT + "table = TaskEvent.__table__\ndelete(table)\n",
        "services/x.py",
        id="dml-of-an-assigned-table",
    ),
    pytest.param(MODEL_IMPORT + "TaskEvent.__table__.insert()\n", "services/x.py", id="table-insert"),
    pytest.param(MODEL_IMPORT + "TaskEvent.__table__.update()\n", "services/x.py", id="table-update"),
    pytest.param(
        "from app.models import tasks\ntasks.TaskEvent.__table__.delete()\n",
        "services/x.py",
        id="table-delete",
    ),
    pytest.param(
        MODEL_IMPORT + "table = TaskEvent.__table__\ntable.delete()\n",
        "services/x.py",
        id="assigned-table-delete",
    ),
    pytest.param(
        MODEL_IMPORT + "session.bulk_insert_mappings(TaskEvent, rows)\n", "services/x.py", id="bulk-insert"
    ),
]
PASSING = [
    pytest.param(
        EMIT + _in_function("await emit_task_event(db, None, t, 'task.log', {}, redactor=r)"),
        "services/task_control.py",
        id="constant-type",
    ),
    pytest.param(
        EMIT
        + LITERAL
        + _in_function(
            "await emit_task_event(s, None, t, kind, {}, redactor=r)",
            "_event(self, s, t, r, kind: Literal['tool.call_started', 'tool.call_finished'])",
        ),
        "tools/gateway.py",
        id="literal-parameter",
    ),
    pytest.param(
        EMIT
        + "import typing as t\n"
        + _in_function(
            "await emit_task_event(s, None, x, type=kind, payload={}, redactor=r)",
            "f(s, x, r, *, kind: t.Literal['task.log'])",
        ),
        "services/x.py",
        id="typing-attribute-literal-by-name",
    ),
    pytest.param(
        "from sqlalchemy import select, update\n"
        + "from app.models.tasks import Task, TaskEvent\n"
        + "select(TaskEvent).where(TaskEvent.task_id == t)\n"
        + "select(TaskEvent.payload).where(TaskEvent.type == 'task.status_changed')\n"
        + "update(Task).values(event_seq=Task.event_seq + 1)\n",
        "services/x.py",
        id="readers",
    ),
    pytest.param(
        EMIT
        + _in_function(
            "seq = await emit_task_event(db, None, t.id, 'task.status_changed', change, redactor=r)",
            "transition(db, t, r, change)",
        ),
        STATES,
        id="status-event-in-transition",
    ),
    pytest.param(
        MODEL_IMPORT + "db.add(TaskEvent(task_id=t, seq=1, type='x', payload={}))\n",
        EVENTS,
        id="model-in-events",
    ),
]


@pytest.mark.parametrize(("source", "module"), FLAGGED)
def test_the_guard_flags(source: str, module: str) -> None:
    assert findings(source, module), source


@pytest.mark.parametrize(("source", "module"), PASSING)
def test_the_guard_passes(source: str, module: str) -> None:
    assert findings(source, module) == []


def _line_of(path: Path, needle: str) -> int:
    """The number of the one line of ``path`` that holds ``needle``."""
    (line,) = [n for n, text in enumerate(path.read_text().splitlines(), start=1) if needle in text]
    return line


def test_the_guard_reads_the_real_writers() -> None:
    """Not vacuous: anywhere else, the real status emit and the real row write are exactly the findings."""
    emit = _line_of(APP / STATES, f"await {EMITTER}(")
    row = _line_of(APP / EVENTS, f"{MODEL}(task_id=")
    assert findings((APP / STATES).read_text(), "workflow/elsewhere.py") == [
        f"workflow/elsewhere.py:{emit}: task.status_changed emitted outside workflow.states.transition"
    ]
    assert findings((APP / EVENTS).read_text(), "services/elsewhere.py") == [
        f"services/elsewhere.py:{row}: TaskEvent constructed outside core/events.py"
    ]


def test_app_is_clean() -> None:
    violations: dict[str, list[str]] = {}
    for path in sorted(APP.rglob("*.py")):
        module = path.relative_to(APP).as_posix()
        if hits := findings(path.read_text(), module):
            violations[module] = hits
    assert violations == {}
