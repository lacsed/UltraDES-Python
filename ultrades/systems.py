"""Common transition-system interfaces and generic algorithms (UltraDES 3.1.0).

UltraDES 3.1.0 adds the namespace ``UltraDES.Systems`` with interfaces shared
by automata, Petri nets and extended finite automata:

* ``ITransitionRelation<TState, TLabel>``: ``Alphabet``, ``Enabled(state)`` and
  ``Successors(state, label)``;
* ``IDeterministicTransitionRelation``: adds ``TryStep(state, label, out next)``;
* ``ILabelledTransitionSystem``: adds ``Name``, ``InitialStates`` and ``IsMarked``;
* ``IDeterministicTransitionSystem``: one ``InitialState``;
* ``IFiniteTransitionSystem``: explicit ``States`` and ``Edges``;
* ``IDiscreteEventSystem<TState>``: a labelled system over ``AbstractEvent``.

``DeterministicFiniteAutomaton``, ``NondeterministicFiniteAutomaton``,
``PetriNetSystem`` (a net with an initial marking, see
:func:`ultrades.petrinets.petri_system`), ``LabeledPetriNet``,
``PetriReachabilityGraph``, ``EfaTransitionSystem`` and
``FiniteTransitionSystem`` implement them, so the functions in this module work
on all of them. They call the generic helpers of ``TransitionSystemAlgorithms``
and fill in ``TState``/``TLabel`` automatically. State spaces are explored up
to ``max_states``; larger spaces raise ``StateSpaceLimitExceededException``
(exported here).

Subclassing the abstract ``DeterministicTransitionSystemBase<TState, TLabel>``
from Python is not supported by pythonnet for generic base classes; build an
explicit system with :func:`finite_transition_system` instead.

The semantics (reachable part, deadlock, nonblocking, reversibility, traces,
generated and marked languages) are the standard ones of Cassandras and
Lafortune [CL08], Chapter 2; strongly connected components use Tarjan's
algorithm [Tar72].

References:
    [CL08] C. G. Cassandras and S. Lafortune, "Introduction to Discrete Event
    Systems", 2nd ed., Springer, 2008. doi:10.1007/978-0-387-68612-7
    [Tar72] R. E. Tarjan, "Depth-first search and linear graph algorithms",
    SIAM J. Comput. 1(2), 146-160, 1972. doi:10.1137/0201010
"""
from __future__ import annotations

from typing import Any, Callable, Iterable, List, Optional, Sequence, Tuple

from ultrades._interop import Int32, as_iterable, generic_arguments, net_list, py_value, to_list, unwrap

import System  # noqa: E402
from System import Func, String, ValueTuple  # noqa: E402
from UltraDES import AbstractEvent  # noqa: E402
from UltraDES.Systems import (  # noqa: E402
    FiniteTransitionSystem,
    IDeterministicTransitionRelation,
    IDeterministicTransitionSystem,
    IDiscreteEventSystem,
    IFiniteTransitionSystem,
    ILabelledTransitionSystem,
    ITransitionRelation,
    StateSpaceLimitExceededException,
    TransitionSystemAlgorithms,
    UndefinedTransitionException,
)

#: Default exploration bound of the generic algorithms (as in C#).
DEFAULT_MAX_STATES = 1_000_000

_INTERFACES = (
    "ITransitionRelation",
    "IDeterministicTransitionRelation",
    "ILabelledTransitionSystem",
    "IDeterministicTransitionSystem",
    "IFiniteTransitionSystem",
    "IDiscreteEventSystem",
)


def _system(value: Any) -> Any:
    """Accept a C# system, a Python facade or a :class:`ultrades.pipes.Run` owner."""

    return unwrap(value)


def _labelled(system: Any):
    system = _system(system)
    return system, generic_arguments(system, "ILabelledTransitionSystem")


def _relation(system: Any):
    system = _system(system)
    s, l = generic_arguments(system, "ITransitionRelation")
    return system, ITransitionRelation[s, l](system)


def _labelled_view(system: Any):
    system, (s, l) = _labelled(system)
    return system, ILabelledTransitionSystem[s, l](system)


def _finite_view(system: Any):
    system = _system(system)
    s, l = generic_arguments(system, "IFiniteTransitionSystem")
    return system, IFiniteTransitionSystem[s, l](system)


def _labels(system: Any, labels: Iterable[Any], label_type: Any):
    from ultrades.pipes import resolve_label

    return net_list(label_type, labels, lambda item: resolve_label(system, item))


def interfaces(system: Any) -> List[str]:
    """Names of the ``UltraDES.Systems`` interfaces implemented by ``system``.

    For example a ``DeterministicFiniteAutomaton`` reports all six interfaces,
    a ``PetriNet`` only the (deterministic) transition relation (give it an
    initial marking with :func:`ultrades.petrinets.petri_system` to get a
    full transition system).
    """

    system = _system(system)
    names = set()
    for candidate in system.GetType().GetInterfaces():
        if candidate.Namespace == "UltraDES.Systems":
            names.add(candidate.Name.split("`")[0])
    return [name for name in _INTERFACES if name in names]


def implements(system: Any, interface: str) -> bool:
    """Whether ``system`` implements the ``UltraDES.Systems`` interface ``interface``."""

    return interface in interfaces(system)


def is_discrete_event_system(system: Any) -> bool:
    """Whether ``system`` is an ``IDiscreteEventSystem`` (labels are UltraDES events)."""

    return implements(system, "IDiscreteEventSystem")


def state_and_label_types(system: Any) -> Tuple[Any, Any]:
    """The .NET types ``(TState, TLabel)`` of a transition relation or system."""

    args = generic_arguments(_system(system), "ITransitionRelation")
    return args[0], args[1]


def alphabet(system: Any) -> List[Any]:
    """The labels (events or transitions) of ``system`` (``ITransitionRelation.Alphabet``)."""

    _, relation = _relation(system)
    return to_list(relation.Alphabet)


def enabled(system: Any, state: Any) -> List[Any]:
    """Labels enabled in ``state`` (``ITransitionRelation.Enabled``)."""

    from ultrades.pipes import resolve_state

    system, relation = _relation(system)
    return to_list(relation.Enabled(resolve_state(system, state)))


def successors(system: Any, state: Any, label: Any) -> List[Any]:
    """States reached from ``state`` by ``label`` (``ITransitionRelation.Successors``)."""

    from ultrades.pipes import resolve_label, resolve_state

    system, relation = _relation(system)
    return to_list(relation.Successors(resolve_state(system, state), resolve_label(system, label)))


def initial_states(system: Any) -> List[Any]:
    """Initial states of a labelled transition system."""

    _, labelled = _labelled_view(system)
    return to_list(labelled.InitialStates)


def is_marked(system: Any, state: Any) -> bool:
    """Whether ``state`` is marked (accepting) in ``system``."""

    from ultrades.pipes import resolve_state

    system, labelled = _labelled_view(system)
    return bool(labelled.IsMarked(resolve_state(system, state)))


def reachable(system: Any, max_states: int = DEFAULT_MAX_STATES) -> List[Any]:
    """States reachable from the initial states, in breadth-first order [CL08, 2.2]."""

    system, (s, l) = _labelled(system)
    return to_list(TransitionSystemAlgorithms.Reachable[s, l](system, Int32(max_states)))


def deadlocks(system: Any, max_states: int = DEFAULT_MAX_STATES) -> List[Any]:
    """Reachable states with no enabled label."""

    system, (s, l) = _labelled(system)
    return to_list(TransitionSystemAlgorithms.Deadlocks[s, l](system, Int32(max_states)))


def is_deadlock_free(system: Any, max_states: int = DEFAULT_MAX_STATES) -> bool:
    """Whether no reachable state is a deadlock."""

    system, (s, l) = _labelled(system)
    return bool(TransitionSystemAlgorithms.IsDeadlockFree[s, l](system, Int32(max_states)))


def is_nonblocking(system: Any, max_states: int = DEFAULT_MAX_STATES) -> bool:
    """Whether a marked state is reachable from every reachable state [CL08, 2.5.1]."""

    system, (s, l) = _labelled(system)
    return bool(TransitionSystemAlgorithms.IsNonblocking[s, l](system, Int32(max_states)))


def is_reversible(system: Any, max_states: int = DEFAULT_MAX_STATES) -> bool:
    """Whether an initial state is reachable from every reachable state."""

    system, (s, l) = _labelled(system)
    return bool(TransitionSystemAlgorithms.IsReversible[s, l](system, Int32(max_states)))


def strongly_connected_components(system: Any, max_states: int = DEFAULT_MAX_STATES) -> List[List[Any]]:
    """Strongly connected components of the reachable part (Tarjan [Tar72])."""

    system, (s, l) = _labelled(system)
    components = TransitionSystemAlgorithms.StronglyConnectedComponents[s, l](system, Int32(max_states))
    return [to_list(component) for component in components]


def traces(system: Any, max_length: int) -> List[List[Any]]:
    """All label sequences of length at most ``max_length`` generated from an initial state.

    The empty trace is included. The number of traces can grow exponentially
    with ``max_length``.
    """

    system, (s, l) = _labelled(system)
    return [to_list(trace) for trace in TransitionSystemAlgorithms.Traces[s, l](system, Int32(max_length))]


def accepts(system: Any, labels: Iterable[Any]) -> bool:
    """Whether the label sequence is in the marked language of ``system`` [CL08, 2.2.2]."""

    system, (s, l) = _labelled(system)
    return bool(TransitionSystemAlgorithms.Accepts[s, l](system, _labels(system, labels, l)))


def generates(system: Any, labels: Iterable[Any]) -> bool:
    """Whether the label sequence is in the generated (prefix-closed) language of ``system``."""

    system, (s, l) = _labelled(system)
    return bool(TransitionSystemAlgorithms.Generates[s, l](system, _labels(system, labels, l)))


def reachability_graph(system: Any, max_states: int = DEFAULT_MAX_STATES):
    """Explicit reachable part as an ``UltraDES.Systems.FiniteTransitionSystem``.

    The result has ``States``, ``InitialStates``, ``MarkedStates``, ``Alphabet``
    and ``Edges`` (triples); see :func:`edges`.
    """

    system, (s, l) = _labelled(system)
    return TransitionSystemAlgorithms.ReachabilityGraph[s, l](system, Int32(max_states))


def edges(system: Any) -> List[Tuple[Any, Any, Any]]:
    """Edges ``(source, label, target)`` of a finite transition system or reachability graph."""

    _, finite = _finite_view(system)
    return [(py_value(edge.Item1), py_value(edge.Item2), py_value(edge.Item3)) for edge in finite.Edges]


def states(system: Any) -> List[Any]:
    """States of a finite transition system (``IFiniteTransitionSystem.States``)."""

    _, finite = _finite_view(system)
    return to_list(finite.States)


def to_automaton(system: Any, state_namer: Optional[Callable[[Any], str]] = None,
                 max_states: int = DEFAULT_MAX_STATES):
    """Explore an event-labelled system into a ``DeterministicFiniteAutomaton``.

    ``system`` must be labelled by UltraDES events (an ``IDiscreteEventSystem``,
    e.g. a ``LabeledPetriNet`` or an ``EfaTransitionSystem``). ``state_namer``
    names the automaton states (default: ``str(state)``). Nondeterministic
    systems are determinized by subset construction [CL08, 2.3.4].
    """

    system, (s, l) = _labelled(system)
    if l.FullName != "UltraDES.AbstractEvent":
        raise TypeError("to_automaton needs a system labelled by UltraDES events")
    namer = Func[s, String](state_namer) if state_namer is not None else None
    return TransitionSystemAlgorithms.ToDeterministicFiniteAutomaton[s](system, namer, Int32(max_states))


def finite_transition_system(name: str, states: Iterable[Any], initial_states: Iterable[Any],
                             alphabet: Iterable[Any], edges: Iterable[Sequence[Any]],
                             marked_states: Iterable[Any] = (), state_type: Any = None,
                             label_type: Any = None):
    """Build an explicit ``FiniteTransitionSystem<TState, TLabel>``.

    States and labels can be any .NET values; Python strings and integers are
    used as ``System.String`` / ``System.Int32``. ``state_type`` and
    ``label_type`` default to the .NET type of the first state and label
    (``System.Object`` when they differ). ``edges`` are ``(source, label,
    target)`` triples. The result implements ``IFiniteTransitionSystem`` and can
    be used with every function of this module and with :mod:`ultrades.pipes`
    (as a set-valued run, :func:`ultrades.pipes.start_set`).
    """

    state_list = [unwrap(x) for x in states]
    label_list = [unwrap(x) for x in alphabet]
    s = state_type or _common_type(state_list)
    l = label_type or _common_type(label_list)
    edge_type = ValueTuple[s, l, s]
    edge_list = net_list(edge_type, edges, lambda e: edge_type(unwrap(e[0]), unwrap(e[1]), unwrap(e[2])))
    return FiniteTransitionSystem[s, l](
        name,
        net_list(s, state_list),
        net_list(s, [unwrap(x) for x in initial_states]),
        net_list(l, label_list),
        edge_list,
        net_list(s, [unwrap(x) for x in marked_states]),
        None,
        None,
    )


def _common_type(values: List[Any]):
    types = set()
    for value in values:
        if isinstance(value, bool):
            types.add(System.Boolean)
        elif isinstance(value, int):
            types.add(System.Int32)
        elif isinstance(value, str):
            types.add(System.String)
        elif isinstance(value, float):
            types.add(System.Double)
        else:
            types.add(type(value))
    if len(types) == 1:
        return types.pop()
    return System.Object


__all__ = [
    "DEFAULT_MAX_STATES",
    "FiniteTransitionSystem",
    "IDeterministicTransitionRelation",
    "IDeterministicTransitionSystem",
    "IDiscreteEventSystem",
    "IFiniteTransitionSystem",
    "ILabelledTransitionSystem",
    "ITransitionRelation",
    "StateSpaceLimitExceededException",
    "UndefinedTransitionException",
    "accepts",
    "alphabet",
    "deadlocks",
    "edges",
    "enabled",
    "finite_transition_system",
    "generates",
    "implements",
    "initial_states",
    "interfaces",
    "is_deadlock_free",
    "is_discrete_event_system",
    "is_marked",
    "is_nonblocking",
    "is_reversible",
    "reachability_graph",
    "reachable",
    "state_and_label_types",
    "states",
    "strongly_connected_components",
    "successors",
    "to_automaton",
    "traces",
]
