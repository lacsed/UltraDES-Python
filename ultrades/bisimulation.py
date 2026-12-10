"""Bisimulation and observation equivalence of automata.

Two automata are *bisimilar* (strongly bisimilar) when each can match every
transition of the other step by step while preserving marking (Milner
[Mil80]). Bisimulation is computed by partition refinement in
O(m log n) (Paige and Tarjan [PT87]; Kanellakis and Smolka [KS90];
Fernandez [Fer90]). *Observation equivalence* (weak bisimulation) is the same
notion after hiding a set of unobservable events, where a step may be preceded
and followed by any number of hidden events [Mil80]. It preserves
nonblocking and is the basis of the abstractions used in compositional
verification (Flordal and Malik [FM09]).

All functions accept deterministic and nondeterministic automata.
Partitions are returned as ``list[frozenset[PythonState]]``; quotients are
automata whose states are the equivalence classes.

References:
    [Mil80] R. Milner, "A Calculus of Communicating Systems", LNCS 92,
    Springer, 1980. doi:10.1007/3-540-10235-3
    [PT87] R. Paige and R. E. Tarjan, "Three Partition Refinement Algorithms",
    SIAM J. Comput. 16(6), 1987. doi:10.1137/0216062
    [KS90] P. C. Kanellakis and S. A. Smolka, "CCS expressions, finite state
    processes, and three problems of equivalence", Information and
    Computation 86(1), 1990. doi:10.1016/0890-5401(90)90025-D
    [Fer90] J.-C. Fernandez, "An implementation of an efficient algorithm for
    bisimulation equivalence", Sci. Comput. Program. 13(2-3), 1990.
    doi:10.1016/0167-6423(90)90071-K
    [FM09] H. Flordal and R. Malik, "Compositional Verification in Supervisory
    Control", SIAM J. Control Optim. 48(3), 2009. doi:10.1137/070695526
"""
from UltraDES.Bisimulation import BisimulationAlgorithms

from ultrades._common import partition_to_python
from ultrades.automata import _to_event_hashset

__all__ = [
    "bisimulation_partition",
    "bisimulation_quotient",
    "is_bisimilar",
    "is_observationally_equivalent",
    "observation_equivalence_partition",
    "observation_equivalence_quotient",
]


def _hidden(events, *automata):
    source = [e for automaton in automata for e in automaton.Events]
    return _to_event_hashset(events, source)


def is_bisimilar(first, second):
    """Return ``True`` if ``first`` and ``second`` are (strongly) bisimilar [Mil80]."""
    return bool(BisimulationAlgorithms.IsBisimilarTo(first, second))


def is_observationally_equivalent(first, second, unobservable_events):
    """Return ``True`` if the automata are observation equivalent [Mil80].

    ``unobservable_events`` are hidden before comparing; they may be event
    objects or names of events of either automaton.
    """
    return bool(
        BisimulationAlgorithms.IsObservationallyEquivalentTo(
            first, second, _hidden(unobservable_events, first, second)
        )
    )


def bisimulation_partition(automaton):
    """Return the coarsest bisimulation partition of the states [PT87]."""
    return partition_to_python(BisimulationAlgorithms.BisimulationPartition(automaton))


def bisimulation_quotient(automaton):
    """Return the quotient automaton of the bisimulation partition.

    For a deterministic automaton the quotient is deterministic and accepts
    the same marked and generated languages.
    """
    return BisimulationAlgorithms.BisimulationQuotient(automaton)


def observation_equivalence_partition(automaton, unobservable_events):
    """Return the coarsest observation-equivalence partition of the states [Mil80], [FM09]."""
    return partition_to_python(
        BisimulationAlgorithms.ObservationEquivalencePartition(automaton, _hidden(unobservable_events, automaton))
    )


def observation_equivalence_quotient(automaton, unobservable_events):
    """Return the observation-equivalence quotient (a nondeterministic automaton).

    This is the conflict-preserving abstraction used in compositional
    nonblocking verification [FM09].
    """
    return BisimulationAlgorithms.ObservationEquivalenceQuotient(automaton, _hidden(unobservable_events, automaton))
