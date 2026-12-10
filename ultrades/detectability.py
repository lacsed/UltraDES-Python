"""Detectability of partially observed discrete event systems.

Detectability asks whether an observer can determine the current state of the
system (strong/weak) or determine it periodically along every / some infinite
run, from the observable events only. UltraDES follows the definitions of Shu,
Lin and Ying [SLY07] and decides them on the *detector*, a nondeterministic
automaton whose states are state estimates of size one or two [SL11]:

* strongly detectable: after a finite delay the current state is known
  exactly along **every** infinite run;
* weakly detectable: the same holds along **some** infinite run;
* strongly periodically detectable: the state is known exactly periodically
  along every infinite run;
* weakly periodically detectable: periodically along some infinite run.

All four properties are evaluated over the infinite observations of the
system (runs with infinitely many observable events). Under the standing
assumptions of [SLY07] (no deadlock, no cycle of unobservable events) this is
their definition; otherwise runs that deadlock or stay forever in an
unobservable cycle are ignored. If the system has no infinite observation at
all, strong and strong periodic detectability hold vacuously, and weak and
weak periodic detectability are false.

``initial_states`` follows :mod:`ultrades.opacity`: ``None`` (default, only the
initial state; changed in UltraDES 3.0.0), ``"all"`` (every state, the
pre-3.0.0 setting where the initial state is unknown) or an iterable of states
or names.

References:
    [SLY07] S. Shu, F. Lin and H. Ying, "Detectability of Discrete Event
    Systems", IEEE TAC 52(12), 2356-2359, 2007. doi:10.1109/TAC.2007.910713
    [SL11] S. Shu and F. Lin, "Generalized detectability for discrete event
    systems", Systems & Control Letters 60(5), 310-317, 2011.
    doi:10.1016/j.sysconle.2011.02.001
"""
from UltraDES.Detectability import DetectabilityAlgorithms

from ultrades._common import event_set, initial_states_argument

__all__ = [
    "create_detector",
    "is_strongly_detectable",
    "is_strongly_periodically_detectable",
    "is_weakly_detectable",
    "is_weakly_periodically_detectable",
]


def _call(method, automaton, unobservable_events, initial_states):
    events = event_set(automaton, unobservable_events)
    x0 = initial_states_argument(automaton, initial_states)
    if x0 is None:
        return method(automaton, events)
    return method(automaton, events, x0)


def is_strongly_detectable(automaton, unobservable_events, initial_states=None):
    """Return ``True`` if the current state is eventually known along every run [SLY07]."""
    return bool(_call(DetectabilityAlgorithms.IsStronglyDetectable, automaton, unobservable_events, initial_states))


def is_weakly_detectable(automaton, unobservable_events, initial_states=None):
    """Return ``True`` if the current state is eventually known along some run [SLY07]."""
    return bool(_call(DetectabilityAlgorithms.IsWeaklyDetectable, automaton, unobservable_events, initial_states))


def is_strongly_periodically_detectable(automaton, unobservable_events, initial_states=None):
    """Return ``True`` if the state is periodically known along every run [SLY07]."""
    return bool(
        _call(DetectabilityAlgorithms.IsStronglyPeriodicallyDetectable, automaton, unobservable_events, initial_states)
    )


def is_weakly_periodically_detectable(automaton, unobservable_events, initial_states=None):
    """Return ``True`` if the state is periodically known along some run [SLY07]."""
    return bool(
        _call(DetectabilityAlgorithms.IsWeaklyPeriodicallyDetectable, automaton, unobservable_events, initial_states)
    )


def create_detector(automaton, unobservable_events, initial_states=None):
    """Build the detector automaton used by the detectability tests.

    The detector is a nondeterministic automaton over the observable events;
    its states are sets of at most two system states, which keeps it
    polynomial in the size of ``automaton`` [SLY07], [SL11].

    Returns:
        ``NondeterministicFiniteAutomaton``. :func:`ultrades.automata.states`
        and :func:`ultrades.automata.transitions` work on it.
    """
    return _call(DetectabilityAlgorithms.CreateDetector, automaton, unobservable_events, initial_states)
