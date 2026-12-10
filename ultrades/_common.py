"""Shared conversion helpers for the UltraDES 3.0.0 wrapper modules."""
from System.Collections.Generic import List

from UltraDES import AbstractState

from ultrades.automata import (
    _as_state,
    _to_automaton_list,
    _to_event_hashset,
    _wrap_state,
)

ALL_STATES = "all"


def initial_states_argument(automaton, initial_states):
    """Convert the ``initial_states`` argument of the analysis wrappers.

    ``None`` keeps the UltraDES default (only the automaton's initial state),
    ``"all"`` uses every state of ``automaton`` (the pre-3.0.0 behavior) and
    any other value is an iterable of states or state names.
    """

    if initial_states is None:
        return None
    result = List[AbstractState]()
    if isinstance(initial_states, str) and initial_states.lower() == ALL_STATES:
        for item in automaton.States:
            result.Add(item)
        return result
    if isinstance(initial_states, str) or not hasattr(initial_states, "__iter__"):
        initial_states = [initial_states]
    source = list(automaton.States)
    for item in initial_states:
        result.Add(_as_state(item, source))
    return result


def event_set(automaton, events):
    """``HashSet<AbstractEvent>`` from events, event names in ``automaton`` or both."""

    return _to_event_hashset(events, automaton.Events)


def partition_to_python(partition):
    """Convert ``List<HashSet<AbstractState>>`` into ``list[frozenset[PythonState]]``."""

    return [frozenset(_wrap_state(item) for item in block) for block in partition]


def big_integer(value):
    """Convert ``System.Numerics.BigInteger`` (or any integer) to ``int``."""

    return int(str(value))


__all__ = [
    "ALL_STATES",
    "big_integer",
    "event_set",
    "initial_states_argument",
    "partition_to_python",
    "_to_automaton_list",
]
