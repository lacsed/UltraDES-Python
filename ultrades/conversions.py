"""Conversions between UltraDES models (new in UltraDES 3.1.0).

====================================  ============================================
From                                  To
====================================  ============================================
``PetriNet`` / ``ExtendedPetriNet``       DFA, NFA (reachability graph), ``LabeledPetriNet``
``LabeledPetriNet``                     DFA (determinized), NFA
``NondeterministicFiniteAutomaton``     DFA (subset construction), ``LabeledPetriNet``, regex
``DeterministicFiniteAutomaton``        NFA, EFA, ``EfaSystem``, ``LabeledPetriNet``, regex
regular expression                    DFA (Thompson construction + subset construction)
core ``TimedEventGraph``                ``PetriNet`` + marking, and back
====================================  ============================================

State-space conversions explore at most ``max_markings`` markings and raise
``UltraDES.Systems.StateSpaceLimitExceededException`` beyond that.

Petri nets to automata follow the reachability-graph construction of Murata
[Mur89, Section IV-A]; labelled nets and the language of a Petri net follow
Cassandras and Lafortune [CL08, Section 4.2]; NFA determinization is the subset
construction [HMU06, Section 2.3.5]; regular expressions use Thompson's
construction [Tho68] and state elimination [HMU06, Section 3.2.2]; automata to
EFAs follow Skoldstam, Akesson and Fabian [SAF07].

References:
    [Mur89] T. Murata, "Petri nets: Properties, analysis and applications",
    Proc. IEEE 77(4), 541-580, 1989. doi:10.1109/5.24143
    [CL08] C. G. Cassandras and S. Lafortune, "Introduction to Discrete Event
    Systems", 2nd ed., Springer, 2008. doi:10.1007/978-0-387-68612-7
    [HMU06] J. E. Hopcroft, R. Motwani and J. D. Ullman, "Introduction to
    Automata Theory, Languages, and Computation", 3rd ed., Addison-Wesley, 2006.
    [Tho68] K. Thompson, "Programming Techniques: Regular expression search
    algorithm", Commun. ACM 11(6), 419-422, 1968. doi:10.1145/363347.363387
    [SAF07] M. Skoldstam, K. Akesson and M. Fabian, "Modeling of discrete event
    systems using finite automata with variables", CDC 2007.
    doi:10.1109/CDC.2007.4434894
    [BCOQ92] F. Baccelli, G. Cohen, G. J. Olsder and J.-P. Quadrat,
    "Synchronization and Linearity", Wiley, 1992.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable, Iterable, Optional, Sequence, Tuple, Union

from ultrades._interop import func, net_list, unwrap
from ultrades.automata import PythonEvent, PythonState, PythonTransition, _convert_transition_to_csharp

from System import Int32  # noqa: E402
from UltraDES import (  # noqa: E402
    AbstractEvent,
    AbstractState,
    DeterministicFiniteAutomaton,
    NondeterministicFiniteAutomaton,
    RegularExpression,
    Transition as _AutomatonTransition,
)
from UltraDES.Efa import EfaSystem  # noqa: E402
from UltraDES.PetriNets import LabeledPetriNet, Marking, Transition  # noqa: E402

DEFAULT_MAX_MARKINGS = 1_000_000

__all__ = [
    "DEFAULT_MAX_MARKINGS",
    "dfa_to_efa",
    "dfa_to_efa_system",
    "dfa_to_nfa",
    "dfa_to_petri_net",
    "efa_system_from_automata",
    "nfa",
    "nfa_to_dfa",
    "nfa_to_petri_net",
    "petri_net_to_dfa",
    "petri_net_to_labeled",
    "petri_net_to_nfa",
    "regex_from_dfa",
    "regex_to_dfa",
    "teg_from_petri_net",
    "teg_to_petri_net",
    "to_dfa",
    "to_nfa",
    "to_regex",
]


def _event_of(event_of: Any):
    """``Func<Transition, AbstractEvent>`` from a callable or mapping (``None`` = by name)."""

    if event_of is None:
        return None
    if isinstance(event_of, Mapping):
        table = event_of

        def lookup(item):
            if item in table:
                return table[item]
            return table.get(str(item), None)

        return func(Transition, AbstractEvent, lookup, unwrap)
    return func(Transition, AbstractEvent, event_of, unwrap)


def _finals(net: Any, final_markings: Optional[Iterable[Any]]):
    if final_markings is None:
        return None
    from ultrades.petrinets import marking_of

    return net_list(Marking, final_markings, lambda m: marking_of(m, net))


def petri_net_to_dfa(net: Any, m0: Any, event_of: Any = None, final_markings: Optional[Iterable[Any]] = None,
                     max_markings: int = DEFAULT_MAX_MARKINGS, name: Optional[str] = None):
    """Reachability graph of a (possibly extended) Petri net as a DFA [Mur89, IV-A].

    States are the reachable markings; transition ``t`` becomes the event
    ``event_of(t)`` (a callable or mapping; default: a controllable event named
    after ``t``). When two transitions share a label the result is
    determinized. ``final_markings`` become the marked states (all markings are
    marked when omitted).
    """

    from ultrades.petrinets import marking_of

    net = unwrap(net)
    return net.ToDeterministicFiniteAutomaton(marking_of(m0, net), _event_of(event_of), _finals(net, final_markings),
                                              Int32(max_markings), name)


def petri_net_to_nfa(net: Any, m0: Any, event_of: Any = None, final_markings: Optional[Iterable[Any]] = None,
                     max_markings: int = DEFAULT_MAX_MARKINGS, name: Optional[str] = None):
    """Reachability graph as an NFA (shared labels are kept nondeterministic)."""

    from ultrades.petrinets import marking_of

    net = unwrap(net)
    return net.ToNondeterministicFiniteAutomaton(marking_of(m0, net), _event_of(event_of),
                                                 _finals(net, final_markings), Int32(max_markings), name)


def petri_net_to_labeled(net: Any, m0: Any, event_of: Any = None, final_markings: Optional[Iterable[Any]] = None):
    """``PetriNet`` to ``LabeledPetriNet`` with labels ``event_of(t)`` [CL08, 4.2].

    ``event_of`` is a mapping or callable from transitions (or their names) to
    events. Transitions without a label, and every transition when
    ``event_of`` is ``None``, become silent (ε). Without ``final_markings``
    every reachable marking is final (prefix-closed language).
    """

    from ultrades.petrinets import marking_of

    net = unwrap(net)
    return net.ToLabeledPetriNet(marking_of(m0, net), _event_of(event_of), _finals(net, final_markings))


def to_dfa(model: Any, max_markings: int = DEFAULT_MAX_MARKINGS):
    """Convert a ``LabeledPetriNet``, NFA or regular expression into a DFA.

    For a labelled net the language is preserved: silent transitions are
    eliminated and the result is determinized [CL08, 4.2]. For an NFA this is
    the subset construction [HMU06, 2.3.5]; for a regular expression, Thompson's
    construction followed by determinization [Tho68].
    """

    model = unwrap(model)
    if isinstance(model, LabeledPetriNet):
        return model.ToDeterministicFiniteAutomaton(Int32(max_markings))
    return model.ToDeterministicFiniteAutomaton()


def to_nfa(model: Any, max_markings: int = DEFAULT_MAX_MARKINGS):
    """Convert a ``LabeledPetriNet`` or a DFA into an NFA."""

    model = unwrap(model)
    if isinstance(model, LabeledPetriNet):
        return model.ToNondeterministicFiniteAutomaton(Int32(max_markings))
    return model.ToNondeterministicFiniteAutomaton()


def to_regex(model: Any):
    """Regular expression of the marked language of a DFA or NFA (state elimination [HMU06, 3.2.2])."""

    model = unwrap(model)
    if isinstance(model, DeterministicFiniteAutomaton):
        return RegularExpression.FromAutomaton(model)
    return model.ToRegularExpression()


def nfa(transitions: Iterable[Any], initial: Any, name: str):
    """Create a ``NondeterministicFiniteAutomaton`` from ``(origin, event, destination)`` triples.

    Same inputs as :func:`ultrades.automata.dfa`, but several transitions may
    leave a state with the same event.
    """

    from ultrades.automata import _convert_event_to_csharp, _convert_state_to_csharp

    items = []
    for index, item in enumerate(transitions):
        if isinstance(item, (PythonTransition, _AutomatonTransition)):
            items.append(_convert_transition_to_csharp(item))
            continue
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            raise TypeError(f"transitions[{index}] must be a Transition or (origin, event, destination)")
        origin, trigger, destination = item
        items.append(_AutomatonTransition(_convert_state_to_csharp(origin), _convert_event_to_csharp(trigger),
                                          _convert_state_to_csharp(destination)))
    return NondeterministicFiniteAutomaton(net_list(_AutomatonTransition, items), _convert_state_to_csharp(initial), name)


def nfa_to_dfa(automaton: Any):
    """Subset construction [HMU06, 2.3.5] (same as ``NFA.ToDeterministicFiniteAutomaton()``)."""

    return unwrap(automaton).ToDeterministicFiniteAutomaton()


def nfa_to_petri_net(automaton: Any):
    """NFA as a state-machine ``LabeledPetriNet`` (one place per state) [CL08, 4.2]."""

    return unwrap(automaton).ToLabeledPetriNet()


def dfa_to_nfa(automaton: Any):
    """A DFA viewed as an NFA (same language)."""

    return unwrap(automaton).ToNondeterministicFiniteAutomaton()


def dfa_to_petri_net(automaton: Any):
    """DFA as a state-machine ``LabeledPetriNet`` (one place per state, one transition per edge)."""

    return unwrap(automaton).ToPetriNet()


def dfa_to_efa(automaton: Any, name: Optional[str] = None):
    """DFA as an ``ExtendedFiniteAutomaton`` without variables [SAF07]."""

    return unwrap(automaton).ToExtendedFiniteAutomaton(name)


def dfa_to_efa_system(automaton: Any):
    """DFA as a one-plant ``EfaSystem`` [SAF07]."""

    return unwrap(automaton).ToEfaSystem()


def efa_system_from_automata(plants: Iterable[Any], specifications: Iterable[Any]):
    """``EfaSystem`` with one EFA per plant and specification automaton [SAF07].

    ``system.FlattenedMonolithicSupervisor()`` then equals the monolithic
    supervisor of the automata.
    """

    return EfaSystem.FromAutomata(net_list(DeterministicFiniteAutomaton, plants, unwrap),
                                  net_list(DeterministicFiniteAutomaton, specifications, unwrap))


def regex_to_dfa(expression: Any):
    """DFA of a ``RegularExpression`` (Thompson construction + subset construction) [Tho68]."""

    return unwrap(expression).ToDeterministicFiniteAutomaton()


def regex_from_dfa(automaton: Any):
    """``RegularExpression.FromAutomaton``: regular expression of the marked language."""

    return RegularExpression.FromAutomaton(unwrap(automaton))


def teg_to_petri_net(graph: Any) -> Tuple[Any, Any]:
    """Core timed event graph to ``(PetriNet, Marking)`` (see :mod:`ultrades.petrinets`)."""

    from ultrades.petrinets import teg_to_petri_net as _impl

    return _impl(graph)


def teg_from_petri_net(net: Any, m0: Any, holding_times: Any, firing_times: Any = None, name: Optional[str] = None):
    """Marked graph with holding times to a core timed event graph [BCOQ92, 2.5]."""

    from ultrades.petrinets import teg_from_petri_net as _impl

    return _impl(net, m0, holding_times, firing_times, name)
