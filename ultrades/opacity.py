"""State-based opacity verification with an explicit set of initial states.

Opacity asks whether an intruder that observes only the observable events can
ever be sure that the system's secret holds. The secret is a set of states
(current-state, initial-state and K-step opacity) or a set of
(initial, final) state pairs (initial-final-state opacity). Every function
returns ``(is_opaque, estimator)``, where ``estimator`` is the automaton built
by UltraDES to decide the property (observer, reverse observer or
delayed-state estimator), which is useful to explain counterexamples.

UltraDES 3.0.0 changed the default set of possible initial states ``X0``: it is
now ``{G.initial_state}``, as in the definitions of Saboori and Hadjicostis
[SHJ07], [SH11], [SH13]. Before 3.0.0 every state was treated as possible
initial state. All functions here take ``initial_states``:

* ``None`` (default): only the automaton's initial state;
* ``"all"``: every state of the automaton (the pre-3.0.0 behavior);
* an iterable of states or state names: that explicit ``X0``.

The functions in :mod:`ultrades.automata` with the same names keep their
original signatures and use the default ``X0``.

References:
    [SHJ07] A. Saboori and C. N. Hadjicostis, "Notions of security and opacity
    in discrete event systems", 46th IEEE CDC, 2007.
    doi:10.1109/CDC.2007.4434515
    [SH11] A. Saboori and C. N. Hadjicostis, "Verification of K-Step Opacity
    and Analysis of Its Complexity", IEEE T-ASE 8(3), 2011.
    doi:10.1109/TASE.2011.2106775
    [SH13] A. Saboori and C. N. Hadjicostis, "Verification of initial-state
    opacity in security applications of discrete event systems", Information
    Sciences 246, 2013. doi:10.1016/j.ins.2013.05.033
    [WL13] Y.-C. Wu and S. Lafortune, "Comparative analysis of related notions
    of opacity in centralized and coordinated architectures", DEDS 23(3), 2013.
    doi:10.1007/s10626-012-0145-z
"""
from UltraDES.Opacity import OpacityAlgorithms

from ultrades._common import event_set, initial_states_argument
from ultrades.automata import _to_abstract_state_hashset, _to_state_pair_hashset

__all__ = [
    "current_state_opacity",
    "initial_final_state_opacity",
    "initial_state_opacity",
    "k_step_opacity",
]


def _call(method, automaton, fixed_args, initial_states):
    x0 = initial_states_argument(automaton, initial_states)
    if x0 is None:
        result, estimator = method(automaton, *fixed_args)
    else:
        result, estimator = method(automaton, *fixed_args, x0, None)
    return bool(result), estimator


def initial_state_opacity(automaton, unobservable_events, secret_states, initial_states=None):
    """Check initial-state opacity (ISO).

    The system is initial-state opaque if, for every observed string that can
    start in a secret initial state, the same observation can also be produced
    from a non-secret initial state, so the intruder never learns that the
    system started in a secret state [SH13].

    Args:
        automaton: The system ``G``.
        unobservable_events: Events the intruder cannot see (objects or names).
        secret_states: Secret initial states (objects or names).
        initial_states: ``None`` (only ``G``'s initial state), ``"all"`` or an
            iterable of states/names; see the module documentation.

    Returns:
        ``(is_opaque, estimator)``.
    """
    return _call(
        OpacityAlgorithms.InitialStateOpacity,
        automaton,
        (event_set(automaton, unobservable_events), _to_abstract_state_hashset(secret_states, automaton.States)),
        initial_states,
    )


def current_state_opacity(automaton, unobservable_events, secret_states, initial_states=None):
    """Check current-state opacity (CSO).

    The system is current-state opaque if the intruder's state estimate after
    any observation is never contained in the secret states, i.e. the observer
    built from the possible initial states never reaches a state made only of
    secret states [SHJ07], [Lin11].

    Args:
        automaton: The system ``G``.
        unobservable_events: Events the intruder cannot see (objects or names).
        secret_states: Secret states (objects or names).
        initial_states: ``None``, ``"all"`` or an iterable of states/names.

    Returns:
        ``(is_opaque, estimator)``; the estimator is the observer automaton.

    References:
        [Lin11] F. Lin, "Opacity of discrete event systems and its
        applications", Automatica 47(3), 2011.
        doi:10.1016/j.automatica.2011.01.002
    """
    return _call(
        OpacityAlgorithms.CurrentStepOpacity,
        automaton,
        (event_set(automaton, unobservable_events), _to_abstract_state_hashset(secret_states, automaton.States)),
        initial_states,
    )


def k_step_opacity(automaton, unobservable_events, secret_states, k, initial_states=None):
    """Check K-step opacity.

    The system is K-step opaque if the intruder can never be sure that the
    system was in a secret state at any of the last ``k`` observation steps.
    UltraDES builds a delayed-state estimator as in Saboori and Hadjicostis
    [SH11]; ``k = 0`` reduces to current-state opacity.

    Args:
        automaton: The system ``G``.
        unobservable_events: Events the intruder cannot see (objects or names).
        secret_states: Secret states (objects or names).
        k: Number of past observation steps the intruder may reason about.
        initial_states: ``None``, ``"all"`` or an iterable of states/names.

    Returns:
        ``(is_opaque, estimator)``.
    """
    return _call(
        OpacityAlgorithms.KStepsOpacity,
        automaton,
        (
            event_set(automaton, unobservable_events),
            _to_abstract_state_hashset(secret_states, automaton.States),
            int(k),
        ),
        initial_states,
    )


def initial_final_state_opacity(automaton, unobservable_events, secret_pairs, initial_states=None):
    """Check initial-final-state opacity (IFO).

    The secret is a set of (initial state, final state) pairs. The system is
    initial-final-state opaque if every observation produced by a run from a
    secret pair is also produced by a run whose (initial, final) pair is not
    secret [WL13].

    Args:
        automaton: The system ``G``.
        unobservable_events: Events the intruder cannot see (objects or names).
        secret_pairs: Iterable of ``(initial, final)`` states or names.
        initial_states: ``None``, ``"all"`` or an iterable of states/names.

    Returns:
        ``(is_opaque, estimator)``.
    """
    return _call(
        OpacityAlgorithms.InitialFinalStateOpacity,
        automaton,
        (event_set(automaton, unobservable_events), _to_state_pair_hashset(secret_pairs, automaton.States)),
        initial_states,
    )
