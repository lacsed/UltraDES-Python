"""Pipe operators and runs (UltraDES 3.1.0).

A *run* is an immutable execution trace through a transition system: the
current state, the labels applied so far (``trace``), whether every step was
defined, and the first label that failed. UltraDES 3.1.0 implements runs as
``UltraDES.Systems.Run<TState, TLabel>`` (deterministic systems) and
``SetRun<TState, TLabel>`` (nondeterministic systems, where the run tracks the
set of current states, i.e. the subset construction on the fly
[CL08, 2.3.4]).

This module wraps them in the Python classes :class:`Run` and :class:`SetRun`:

* ``run | label`` (or ``run | [l1, l2]``) is *lenient*: an undefined step does
  not raise; the run becomes undefined (``is_defined`` is ``False``) and
  ``failed_label`` records the label;
* ``run >> label`` and :meth:`Run.step` are *strict*: an undefined step raises
  ``UndefinedTransitionException``;
* :func:`execute` is strict and returns the final state; :func:`try_execute`
  returns ``(ok, final_state)``.

Labels may be UltraDES events, Petri net transitions, the Python facades of
:mod:`ultrades.automata` or *names* (resolved against the alphabet of the
system). ``state, defined = run`` deconstructs a run as in C#.

The same operators exist directly on the C# objects when the right operand is
a C# label (``G | e`` with ``e`` a C# ``Event``); use :func:`start` to also accept
Python facades and names.

References:
    [CL08] C. G. Cassandras and S. Lafortune, "Introduction to Discrete Event
    Systems", 2nd ed., Springer, 2008. doi:10.1007/978-0-387-68612-7
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, List, Optional, Tuple

from ultrades._interop import as_iterable, func, generic_arguments, name_of, net_list, py_value, to_list, unwrap

from System import Boolean  # noqa: E402
from UltraDES import AbstractState, DeterministicFiniteAutomaton, NondeterministicFiniteAutomaton  # noqa: E402
from UltraDES.Systems import (  # noqa: E402
    IDeterministicTransitionRelation,
    IFiniteTransitionSystem,
    ITransitionRelation,
    Run as _CsRun,
    RunExtensions,
    UndefinedTransitionException,
)

__all__ = [
    "Run",
    "SetRun",
    "UndefinedTransitionException",
    "execute",
    "resolve_label",
    "resolve_state",
    "run",
    "start",
    "start_at",
    "start_set",
    "try_execute",
    "try_step",
]


def _alphabet(system: Any) -> List[Any]:
    for attribute in ("Alphabet", "Events", "Transitions"):
        try:
            return list(getattr(system, attribute))
        except Exception:
            continue
    try:
        s, l = generic_arguments(system, "ITransitionRelation")
        return list(ITransitionRelation[s, l](system).Alphabet)
    except Exception:
        return []


def resolve_label(system: Any, label: Any) -> Any:
    """Return the .NET label for ``label`` (object, facade or name) in ``system``."""

    label = unwrap(label)
    if not isinstance(label, str):
        return label
    for candidate in _alphabet(system):
        if name_of(candidate) == label or str(candidate) == label:
            return candidate
    raise ValueError(f"Unknown label '{label}'")


def resolve_state(system: Any, state: Any) -> Any:
    """Return the .NET state for ``state`` (object, facade or name) in ``system``."""

    state = unwrap(state)
    if not isinstance(state, str):
        return state
    try:
        candidates = list(system.States)
    except Exception:
        try:
            s, l = generic_arguments(system, "IFiniteTransitionSystem")
            candidates = list(IFiniteTransitionSystem[s, l](system).States)
        except Exception:
            candidates = []
    for candidate in candidates:
        if name_of(candidate) == state or str(candidate) == state:
            return candidate
    raise ValueError(f"Unknown state '{state}'")


def _label_list(system: Any, labels: Any, label_type: Any):
    if isinstance(labels, (list, tuple)):
        return net_list(label_type, labels, lambda item: resolve_label(system, item))
    return None


class Run:
    """A deterministic run (wraps ``UltraDES.Systems.Run<TState, TLabel>``).

    Create one with :func:`start`. Runs are immutable: every operation returns
    a new :class:`Run`.
    """

    __slots__ = ("_run", "_system")

    def __init__(self, run: Any, system: Any = None):
        self._run = run
        self._system = system if system is not None else run.Relation

    # --- C# interop ---------------------------------------------------
    def _to_csharp(self):
        return self._run

    def _label_type(self):
        return generic_arguments(self._run, "Run")[1]

    def _apply(self, labels: Any, strict: bool) -> "Run":
        many = _label_list(self._system, labels, self._label_type())
        if many is not None:
            result = self._run.Step(many) if strict else self._run.Then(many)
        else:
            label = resolve_label(self._system, labels)
            result = self._run.Step(label) if strict else self._run.Then(label)
        return Run(result, self._system)

    # --- operators ------------------------------------------------------
    def __or__(self, labels: Any) -> "Run":
        """Lenient step: ``run | label`` or ``run | [l1, l2, ...]``."""

        return self._apply(labels, strict=False)

    def __rshift__(self, labels: Any) -> "Run":
        """Strict step: raises ``UndefinedTransitionException`` when undefined."""

        return self._apply(labels, strict=True)

    def then(self, *labels: Any) -> "Run":
        """Lenient step by one or more labels (same as ``|``)."""

        return self._apply(list(labels), strict=False)

    def step(self, *labels: Any) -> "Run":
        """Strict step by one or more labels (same as ``>>``)."""

        return self._apply(list(labels), strict=True)

    def try_step(self, label: Any) -> Optional["Run"]:
        """One strict step that returns ``None`` instead of raising."""

        ok, nxt = self._run.TryStep(resolve_label(self._system, label), self._run)
        return Run(nxt, self._system) if ok else None

    def tick(self, tick: Any = None) -> "Run":
        """Lenient step by the timed-DES ``tick`` event (``UltraDES.Timed.TimedRun.Tick``)."""

        from ultrades.timed import tick as _tick

        return _tick(self, tick)

    def ticks(self, count: int, tick: Any = None) -> "Run":
        """Lenient step by ``count`` ticks (``TimedRun.Ticks``)."""

        from ultrades.timed import ticks as _ticks

        return _ticks(self, count, tick)

    # --- properties -----------------------------------------------------
    @property
    def state(self) -> Any:
        """Current state (the last defined state when the run failed)."""

        return py_value(self._run.State)

    @property
    def is_defined(self) -> bool:
        """Whether every step so far was defined."""

        return bool(self._run.IsDefined)

    @property
    def has_failed(self) -> bool:
        """Whether some step was undefined (``not is_defined``)."""

        return bool(self._run.HasFailed)

    @property
    def is_marked(self) -> bool:
        """Whether the run is defined and its state is marked."""

        return bool(self._run.IsMarked)

    @property
    def failed_label(self) -> Any:
        """The first undefined label, or ``None``."""

        return py_value(self._run.FailedLabel)

    @property
    def trace(self) -> List[Any]:
        """Labels applied successfully, in order."""

        return to_list(self._run.Trace)

    @property
    def enabled(self) -> List[Any]:
        """Labels enabled in the current state (empty when the run failed)."""

        return to_list(self._run.Enabled)

    @property
    def system(self) -> Any:
        """The underlying transition relation or system."""

        return self._system

    def __iter__(self):
        """Deconstruction: ``state, defined = run``."""

        return iter((self.state, self.is_defined))

    def __eq__(self, other: Any) -> bool:
        return bool(self._run.Equals(unwrap(other)))

    def __hash__(self) -> int:
        return int(self._run.GetHashCode())

    def __repr__(self) -> str:
        return f"Run({self._run})"

    def __str__(self) -> str:
        return str(self._run)


class SetRun:
    """A set-valued run over a (possibly nondeterministic) system (wraps ``SetRun``)."""

    __slots__ = ("_run", "_system")

    def __init__(self, run: Any, system: Any = None):
        self._run = run
        self._system = system if system is not None else run.Relation

    def _to_csharp(self):
        return self._run

    def _apply(self, labels: Any) -> "SetRun":
        label_type = generic_arguments(self._run, "SetRun")[1]
        many = _label_list(self._system, labels, label_type)
        if many is not None:
            return SetRun(self._run.Then(many), self._system)
        return SetRun(self._run.Then(resolve_label(self._system, labels)), self._system)

    def __or__(self, labels: Any) -> "SetRun":
        """Step every current state by ``labels`` (never raises)."""

        return self._apply(labels)

    def then(self, *labels: Any) -> "SetRun":
        """Same as ``|`` for one or more labels."""

        return self._apply(list(labels))

    @property
    def states(self) -> List[Any]:
        """Current set of states."""

        return to_list(self._run.States)

    @property
    def is_empty(self) -> bool:
        """Whether no state is reachable by the trace (the trace is not generated)."""

        return bool(self._run.IsEmpty)

    @property
    def contains_marked(self) -> bool:
        """Whether some current state is marked (the trace is accepted)."""

        return bool(self._run.ContainsMarked)

    @property
    def trace(self) -> List[Any]:
        return to_list(self._run.Trace)

    @property
    def enabled(self) -> List[Any]:
        """Labels enabled in at least one current state."""

        return to_list(self._run.Enabled)

    @property
    def system(self) -> Any:
        return self._system

    def __eq__(self, other: Any) -> bool:
        return bool(self._run.Equals(unwrap(other)))

    def __hash__(self) -> int:
        return int(self._run.GetHashCode())

    def __repr__(self) -> str:
        return f"SetRun({self._run})"

    def __str__(self) -> str:
        return str(self._run)


def _is_petri_net(system: Any) -> bool:
    return system.GetType().FullName == "UltraDES.PetriNets.PetriNet"


def start(system: Any, initial: Any = None, is_marked: Optional[Callable[[Any], bool]] = None):
    """Start a run at the initial state of ``system``.

    * automata, EFAs, EFA systems, ``PetriNetSystem`` and other deterministic
      transition systems start at their initial state (or at ``initial``);
    * a plain ``PetriNet`` needs the initial marking ``initial`` (any input
      accepted by :func:`ultrades.petrinets.marking_of`) and optionally an
      ``is_marked(marking) -> bool`` predicate;
    * a nondeterministic automaton (or any system that is not deterministic)
      returns a :class:`SetRun`.

    Returns a :class:`Run` (or :class:`SetRun`) that supports ``|`` and ``>>``.
    """

    system = unwrap(system)
    if isinstance(system, NondeterministicFiniteAutomaton):
        return SetRun(system.Start(), system)
    if _is_petri_net(system):
        if initial is None:
            raise TypeError("a PetriNet run needs the initial marking")
        from ultrades.petrinets import marking_of
        from UltraDES.PetriNets import Marking

        predicate = func(Marking, Boolean, is_marked) if is_marked is not None else None
        return Run(system.Start(marking_of(initial, system), predicate), system)
    if initial is not None:
        return start_at(system, initial)
    try:
        return Run(system.Start(), system)
    except (AttributeError, TypeError):
        pass
    try:
        s, l = generic_arguments(system, "IDeterministicTransitionSystem")
    except TypeError:
        return start_set(system)
    return Run(RunExtensions.Start[s, l](system), system)


def start_at(system: Any, state: Any):
    """Start a deterministic run at an arbitrary ``state`` (object or name)."""

    system = unwrap(system)
    state = resolve_state(system, state)
    try:
        return Run(system.StartAt(state), system)
    except (AttributeError, TypeError):
        s, l = generic_arguments(system, "IDeterministicTransitionSystem")
        return Run(RunExtensions.StartAt[s, l](system, state), system)


def start_set(system: Any) -> SetRun:
    """Start a :class:`SetRun` at the set of initial states of any labelled system."""

    system = unwrap(system)
    if isinstance(system, NondeterministicFiniteAutomaton):
        return SetRun(system.Start(), system)
    s, l = generic_arguments(system, "ILabelledTransitionSystem")
    return SetRun(RunExtensions.StartSet[s, l](system), system)


def run(system: Any, *labels: Any):
    """Lenient run of ``labels`` from the initial state (``system | l1 | l2 ...``)."""

    result = start(system)
    return result.then(*labels) if labels else result


def execute(system: Any, *labels: Any) -> Any:
    """Strict run of ``labels``; returns the final state.

    Raises ``UndefinedTransitionException`` at the first undefined label.
    Accepts ``execute(G, a, b)`` or ``execute(G, [a, b])``.
    """

    if len(labels) == 1 and isinstance(labels[0], (list, tuple)):
        labels = tuple(labels[0])
    return start(system).step(*labels).state


def try_execute(system: Any, labels: Iterable[Any]) -> Tuple[bool, Any]:
    """``(ok, final_state)`` of a strict run; ``final_state`` is ``None`` when not ok."""

    result = start(system).then(*as_iterable(labels))
    return (True, result.state) if result.is_defined else (False, None)


def try_step(system: Any, state: Any, label: Any) -> Optional[Any]:
    """The successor of ``state`` by ``label`` in a deterministic system, or ``None``."""

    system = unwrap(system)
    resolved_state = resolve_state(system, state)
    resolved_label = resolve_label(system, label)
    s, l = generic_arguments(system, "IDeterministicTransitionRelation")
    relation = IDeterministicTransitionRelation[s, l](system)
    ok, nxt = relation.TryStep(resolved_state, resolved_label, resolved_state)
    return py_value(nxt) if ok else None
