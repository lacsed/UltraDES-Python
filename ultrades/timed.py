"""Discrete-time timed DES (Brandin and Wonham) and timed runs.

Wraps ``UltraDES.Timed`` (added in UltraDES 3.0.1; ``TimedRun`` added in 3.1.0).
An activity transition graph (ATG) lists activities and events with lower and
upper time bounds counted in ``tick`` events; :func:`to_timed_transition_graph`
expands it into the timed transition graph (TTG), an ordinary DFA with the
``tick`` event [BW94, Section II]. :func:`supremal_controllable_sublanguage`
and :func:`monolithic_supervisor` implement timed supervisory control, where
``tick`` may only be preempted by *forcible* events [BW94, Section IV].

:func:`tick`, :func:`ticks` and :func:`step_ticks` advance a run of
:mod:`ultrades.pipes` by ``tick`` events.

References:
    [BW94] B. A. Brandin and W. M. Wonham, "Supervisory control of timed
    discrete-event systems", IEEE TAC 39(2), 329-342, 1994.
    doi:10.1109/9.272327
    [WC19] W. M. Wonham and K. Cai, "Supervisory Control of Discrete-Event
    Systems", Springer, 2019, Chapter 9. doi:10.1007/978-3-319-77452-7
"""
from __future__ import annotations

from typing import Any, Iterable, List, Optional, Tuple

from ultrades._interop import Int32, net_list, py_value, to_list, unwrap

from System import Boolean, String  # noqa: E402
from UltraDES import AbstractEvent, DeterministicFiniteAutomaton  # noqa: E402
from UltraDES.Timed import ActivityTransitionGraph, TdesSupervisoryControl, TimedRun  # noqa: E402

#: The default ``tick`` event (``TdesSupervisoryControl.DefaultTick``).
DEFAULT_TICK = py_value(TdesSupervisoryControl.DefaultTick)

__all__ = [
    "DEFAULT_TICK",
    "activities",
    "activity_transition_graph",
    "add_transition",
    "controllability_violations",
    "events",
    "initial_activity",
    "is_activity_loop_free",
    "is_controllable",
    "marked_activities",
    "monolithic_supervisor",
    "set_time_bounds",
    "step_ticks",
    "supremal_controllable_sublanguage",
    "tick",
    "tick_preemptions",
    "ticks",
    "time_bounds",
    "to_timed_transition_graph",
    "transitions",
]


def _tick(value: Any):
    return None if value is None else unwrap(value)


def _events(values: Iterable[Any]):
    return net_list(AbstractEvent, values, unwrap)


def activity_transition_graph(name: str, activities: Iterable[str], initial: str,
                              marked: Iterable[str] = ()) -> Any:
    """Create an ``ActivityTransitionGraph`` with named activities [BW94]."""

    return ActivityTransitionGraph(str(name), net_list(String, activities, str), str(initial),
                                   net_list(String, marked, str))


def add_transition(graph: Any, source: str, event: Any, target: str, lower: Optional[int] = None,
                   upper: Optional[int] = None) -> Any:
    """Add ``source --event--> target``; optionally set the event's time bounds.

    ``lower`` and ``upper`` count ticks; ``upper=None`` with a ``lower`` means
    "remote" (no deadline, ``∞`` in [BW94]). Returns the graph.
    """

    graph = unwrap(graph)
    if lower is None and upper is None:
        return graph.AddTransition(str(source), unwrap(event), str(target))
    upper_value = None if upper is None else Int32(upper)
    return graph.AddTransition(str(source), unwrap(event), str(target), Int32(lower or 0), upper_value)


def set_time_bounds(graph: Any, event: Any, lower: int, upper: Optional[int]) -> Any:
    """Set the lower/upper tick bounds of ``event`` (``upper=None`` means no deadline)."""

    upper_value = None if upper is None else Int32(upper)
    return unwrap(graph).SetTimeBounds(unwrap(event), Int32(lower), upper_value)


def time_bounds(graph: Any, event: Any) -> Tuple[int, Optional[int]]:
    """``(lower, upper)`` of ``event`` (``upper`` is ``None`` for no deadline)."""

    bounds = unwrap(graph).GetTimeBounds(unwrap(event))
    upper = bounds.Item2
    return int(bounds.Item1), (None if upper is None else int(upper))


def activities(graph: Any) -> List[str]:
    """Activity names of an ``ActivityTransitionGraph`` in declaration order [BW94]."""

    return [str(a) for a in unwrap(graph).Activities]


def initial_activity(graph: Any) -> str:
    """Initial activity name of an ``ActivityTransitionGraph`` [BW94]."""

    return str(unwrap(graph).InitialActivity)


def marked_activities(graph: Any) -> List[str]:
    """Marked activity names of an ``ActivityTransitionGraph`` [BW94]."""

    return [str(a) for a in unwrap(graph).MarkedActivities]


def events(graph: Any) -> List[Any]:
    """Activity events of an ``ActivityTransitionGraph`` in order of first use [BW94]."""

    return to_list(unwrap(graph).Events)


def transitions(graph: Any) -> List[Tuple[str, Any, str]]:
    """Activity transitions ``(source, event, target)`` of an ``ActivityTransitionGraph`` [BW94]."""

    return [(str(t.Item1), py_value(t.Item2), str(t.Item3)) for t in unwrap(graph).Transitions]


def to_timed_transition_graph(graph: Any, tick: Any = None, max_states: int = 1_000_000):
    """Expand an ATG into its timed transition graph (a DFA with ``tick``) [BW94, Section II]."""

    return unwrap(graph).ToTimedTransitionGraph(_tick(tick), Int32(max_states))


def is_activity_loop_free(tdes: Any, tick: Any = None) -> bool:
    """Whether the TTG has no loop of non-tick events (time always progresses) [BW94]."""

    return bool(TdesSupervisoryControl.IsActivityLoopFree(unwrap(tdes), _tick(tick)))


def is_controllable(plant: Any, supervisor: Any, forcible: Iterable[Any], tick: Any = None) -> bool:
    """Timed controllability: ``tick`` may only be disabled when a forcible event is
    enabled (preemption) [BW94, Section IV]."""

    return bool(TdesSupervisoryControl.IsControllable(unwrap(plant), unwrap(supervisor), _events(forcible), _tick(tick)))


def controllability_violations(plant: Any, supervisor: Any, forcible: Iterable[Any],
                               tick: Any = None) -> List[Tuple[Any, Any, Any]]:
    """``(plant state, supervisor state, disabled event)`` triples that violate timed controllability."""

    result = TdesSupervisoryControl.ControllabilityViolations(unwrap(plant), unwrap(supervisor), _events(forcible),
                                                              _tick(tick))
    return [(py_value(v.Item1), py_value(v.Item2), py_value(v.Item3)) for v in result]


def tick_preemptions(plant: Any, supervisor: Any, forcible: Iterable[Any],
                     tick: Any = None) -> List[Tuple[Any, Any, List[Any]]]:
    """States where the supervisor disables ``tick``, with the forcible events that preempt it."""

    result = TdesSupervisoryControl.TickPreemptions(unwrap(plant), unwrap(supervisor), _events(forcible), _tick(tick))
    return [(py_value(v.Item1), py_value(v.Item2), to_list(v.Item3)) for v in result]


def supremal_controllable_sublanguage(plant: Any, specification: Any, forcible: Iterable[Any], tick: Any = None,
                                      nonblocking: bool = True):
    """Supremal timed-controllable (and nonblocking) sublanguage [BW94, Theorem 4]."""

    return TdesSupervisoryControl.SupremalControllableSublanguage(unwrap(plant), unwrap(specification),
                                                                  _events(forcible), _tick(tick),
                                                                  Boolean(bool(nonblocking)))


def monolithic_supervisor(plants: Iterable[Any], specifications: Iterable[Any], forcible: Iterable[Any],
                          tick: Any = None, nonblocking: bool = True):
    """Timed monolithic supervisor of component TTGs and specifications [BW94]."""

    return TdesSupervisoryControl.MonolithicSupervisor(
        net_list(DeterministicFiniteAutomaton, plants, unwrap),
        net_list(DeterministicFiniteAutomaton, specifications, unwrap),
        _events(forcible), _tick(tick), Boolean(bool(nonblocking)))


def _run(run: Any):
    from ultrades.pipes import Run

    return (run, run._to_csharp()) if isinstance(run, Run) else (None, unwrap(run))


def _rewrap(original: Any, result: Any):
    from ultrades.pipes import Run

    return Run(result, original.system) if original is not None else result


def tick(run: Any, tick_event: Any = None):
    """Lenient step by one ``tick`` (``TimedRun.Tick``, 3.1.0). Accepts a :class:`ultrades.pipes.Run`."""

    original, csharp = _run(run)
    return _rewrap(original, TimedRun.Tick(csharp, _tick(tick_event)))


def ticks(run: Any, count: int, tick_event: Any = None):
    """Lenient step by ``count`` ticks (``TimedRun.Ticks``)."""

    original, csharp = _run(run)
    return _rewrap(original, TimedRun.Ticks(csharp, Int32(count), _tick(tick_event)))


def step_ticks(run: Any, count: int, tick_event: Any = None):
    """Strict step by ``count`` ticks (``TimedRun.StepTicks``); raises when a tick is undefined."""

    original, csharp = _run(run)
    return _rewrap(original, TimedRun.StepTicks(csharp, Int32(count), _tick(tick_event)))
