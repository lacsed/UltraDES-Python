"""Symbolic (BDD-based) supervisor synthesis, new in UltraDES 3.0.0.

The functions here compute the same supremal controllable and nonblocking
supervisor as :func:`ultrades.automata.monolithic_supervisor` (Ramadge and
Wonham [RW87], [WR87]) but represent sets of states and transition relations
with reduced ordered binary decision diagrams (Bryant [Bry86]) instead of
enumerating the synchronous product. This handles state spaces far beyond
explicit synthesis. The engine follows Algorithm 1 (symbolic fixpoint
synthesis) and Algorithm 6 (efficient application of state-exclusion
requirements) of Thuijsman, Hendriks and Reniers [THR24], with BDD variable
orders from the same paper (weighted Cuthill-McKee, Sloan [Slo89] and the
DCSH combination) and Ciardo-style saturation [CLS01] as an alternative to
chaining for reachability.

The result is a ``UltraDES.Symbolic.SymbolicSupervisor``: query it with
:func:`enabled_events`, :func:`is_allowed`, :func:`step` and friends, read its
statistics with :func:`statistics`, or expand it into an explicit automaton
with :func:`to_automaton` when it is small enough.

A composite state is a tuple with one state per component automaton, in the
order of :func:`component_automata` (plants first, then specifications, in the
order given to synthesis). States can be given as objects or names.

References:
    [RW87] P. J. Ramadge and W. M. Wonham, "Supervisory Control of a Class of
    Discrete Event Processes", SIAM J. Control Optim. 25(1), 1987.
    doi:10.1137/0325013
    [WR87] W. M. Wonham and P. J. Ramadge, "On the Supremal Controllable
    Sublanguage of a Given Language", SIAM J. Control Optim. 25(3), 1987.
    doi:10.1137/0325036
    [Bry86] R. E. Bryant, "Graph-Based Algorithms for Boolean Function
    Manipulation", IEEE Trans. Computers C-35(8), 1986.
    doi:10.1109/TC.1986.1676819
    [CLS01] G. Ciardo, G. Luettgen and R. Siminiceanu, "Saturation: An
    Efficient Iteration Strategy for Symbolic State-Space Generation", TACAS
    2001, LNCS 2031. doi:10.1007/3-540-45319-9_23
    [Slo89] S. W. Sloan, "A FORTRAN program for profile and wavefront
    reduction", Int. J. Numer. Methods Eng. 28(11), 1989.
    doi:10.1002/nme.1620281111
    [THR24] S. B. Thuijsman, D. Hendriks and M. A. Reniers, "Reducing the
    computational effort of symbolic supervisor synthesis", DEDS 34, 2024.
    doi:10.1007/s10626-024-00403-4
    [MMF14] S. Mohajerani, R. Malik and M. Fabian, "A Framework for
    Compositional Synthesis of Modular Nonblocking Supervisors", IEEE TAC
    59(1), 2014. doi:10.1109/TAC.2013.2283109
"""
import re

from System import Array, ValueTuple
from System.Numerics import BigInteger
from System.Collections.Generic import List

from UltraDES import AbstractEvent, AbstractState, DeterministicFiniteAutomaton
from UltraDES.Symbolic import (
    StateExclusionApplication,
    SymbolicEdgeOrder,
    SymbolicReachabilityAlgorithm,
    SymbolicStateExclusion,
    SymbolicSupervisor,
    SymbolicSynthesisOptions,
    SymbolicVariableOrder,
)

from ultrades._common import big_integer
from ultrades.automata import (
    PythonEvent,
    PythonState,
    _as_event,
    _as_state,
    _compositional_statistics,
    _to_automaton_list,
    _wrap_event,
    _wrap_state,
)

__all__ = [
    "EDGE_ORDERS",
    "REACHABILITY_ALGORITHMS",
    "STATE_EXCLUSION_APPLICATIONS",
    "VARIABLE_ORDERS",
    "component_automata",
    "compositional_modular_supervisors",
    "enabled_events",
    "events",
    "initial_state",
    "is_allowed",
    "is_conflicting",
    "is_empty",
    "is_enabled",
    "is_reachable",
    "monolithic_supervisor",
    "reachable_state_count",
    "state_exclusion",
    "statistics",
    "step",
    "synthesis_options",
    "to_automaton",
]


def _names(enum_type):
    from System import Enum

    return tuple(str(name) for name in Enum.GetNames(enum_type))


#: Accepted values for ``variable_order`` (default ``"Dcsh"``).
VARIABLE_ORDERS = _names(SymbolicVariableOrder)
#: Accepted values for ``edge_order`` (default ``"Model"``).
EDGE_ORDERS = _names(SymbolicEdgeOrder)
#: Accepted values for ``reachability_algorithm`` (default ``"Chaining"``).
REACHABILITY_ALGORITHMS = _names(SymbolicReachabilityAlgorithm)
#: Accepted values for ``state_exclusion_application`` (default ``"Efficient"``).
STATE_EXCLUSION_APPLICATIONS = _names(StateExclusionApplication)


def _normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _enum_value(enum_type, value, argument):
    if isinstance(value, enum_type):
        return value
    from System import Enum

    wanted = _normalize(value)
    for name in Enum.GetNames(enum_type):
        if _normalize(name) == wanted:
            return Enum.Parse(enum_type, name)
    raise ValueError(f"{argument} must be one of {', '.join(_names(enum_type))}; got {value!r}")


_OPTION_PROPERTIES = {
    "variable_order": ("VariableOrder", SymbolicVariableOrder),
    "edge_order": ("EdgeOrder", SymbolicEdgeOrder),
    "reachability_algorithm": ("ReachabilityAlgorithm", SymbolicReachabilityAlgorithm),
    "state_exclusion_application": ("StateExclusionApplication", StateExclusionApplication),
    "non_blocking": ("NonBlocking", bool),
    "compute_reachable_states": ("ComputeReachableStates", bool),
    "exact_peak_tracking": ("ExactPeakTracking", bool),
    "share_bdd_manager_across_modules": ("ShareBddManagerAcrossModules", bool),
    "initial_node_capacity": ("InitialNodeCapacity", int),
    "cache_size": ("CacheSize", int),
    "max_cache_size": ("MaxCacheSize", int),
    "random_seed": ("RandomSeed", int),
}


def synthesis_options(options=None, **settings):
    """Create (or copy and update) a ``SymbolicSynthesisOptions`` object.

    Keyword arguments use snake_case names; enumeration values may be given as
    the .NET enum value or as a case-insensitive name (``"sloan"``,
    ``"reverse_sloan"``, ``"Saturation"``...).

    Args:
        options: Existing ``SymbolicSynthesisOptions`` to copy, or ``None``.
        variable_order: BDD variable order, one of :data:`VARIABLE_ORDERS`.
            ``"Dcsh"`` (default) evaluates weighted Cuthill-McKee, Sloan and
            their reverses and keeps the one with the lowest Weighted Event
            Span [THR24], [Slo89].
        edge_order: Order in which per-event transition relations are applied,
            one of :data:`EDGE_ORDERS` (default ``"Model"``) [THR24].
        reachability_algorithm: ``"Legacy"``, ``"Chaining"`` (default) or
            ``"Saturation"`` [CLS01]. All compute the same fixpoint and the same
            supervisor; they differ in intermediate BDD sizes.
        state_exclusion_application: ``"Efficient"`` (default, Algorithm 6 of
            [THR24]) or ``"Naive"``.
        non_blocking: Require nonblocking (default ``True``). With ``False``
            only controllability (safety) is enforced.
        compute_reachable_states: Restrict the result to the forward reachable
            controlled states and count them (default ``True``). ``False``
            skips the forward pass, like ESCET's ``cifdatasynth`` without
            ``--forward-reach``.
        exact_peak_tracking: Track the exact BDD node peak (slower; default
            ``False``).
        share_bdd_manager_across_modules: For modular synthesis, reuse one BDD
            manager across modules and conflict checks (default ``True``).
        initial_node_capacity, cache_size, max_cache_size: BDD node table and
            operation-cache sizes (defaults 4096, 4096 and 1048576).
        random_seed: Seed for ``edge_order="Random"`` (default 0).
        state_exclusions: Iterable of forbidden state combinations, each
            created with :func:`state_exclusion` or given as a list of
            ``(automaton, state)`` pairs.

    Returns:
        ``UltraDES.Symbolic.SymbolicSynthesisOptions``.
    """
    result = SymbolicSynthesisOptions()
    if options is not None:
        for name, (prop, _) in _OPTION_PROPERTIES.items():
            setattr(result, prop, getattr(options, prop))
        exclusions = List[SymbolicStateExclusion]()
        for item in options.StateExclusions or []:
            exclusions.Add(item)
        result.StateExclusions = exclusions
    for key, value in settings.items():
        if key == "state_exclusions":
            exclusions = List[SymbolicStateExclusion]()
            for item in value or []:
                exclusions.Add(item if isinstance(item, SymbolicStateExclusion) else state_exclusion(*item))
            result.StateExclusions = exclusions
            continue
        if key not in _OPTION_PROPERTIES:
            raise TypeError(f"unknown symbolic synthesis option {key!r}")
        prop, kind = _OPTION_PROPERTIES[key]
        if kind is bool:
            value = bool(value)
        elif kind is int:
            value = int(value)
        else:
            value = _enum_value(kind, value, key)
        setattr(result, prop, value)
    return result


def state_exclusion(*pairs):
    """Create a forbidden combination of component states.

    Each argument is an ``(automaton, state)`` pair (the state as object or
    name). The combination is excluded from the controlled behavior, like a
    CIF state-exclusion requirement invariant. Pass the result through
    ``synthesis_options(state_exclusions=[...])``.

    Example:
        ``state_exclusion((M1, "working"), (M2, "working"))`` forbids the two
        machines from working at the same time.
    """
    if not pairs:
        raise ValueError("a state exclusion needs at least one (automaton, state) pair")
    pair_type = ValueTuple[DeterministicFiniteAutomaton, AbstractState]
    items = [pair_type(automaton, _as_state(state_like, list(automaton.States))) for automaton, state_like in pairs]
    return SymbolicStateExclusion(Array[ValueTuple[DeterministicFiniteAutomaton, AbstractState]](items))


def _options(options, settings):
    if options is None and not settings:
        return None
    return synthesis_options(options, **settings)


def monolithic_supervisor(plants, specifications, options=None, **settings):
    """Synthesize the monolithic supervisor symbolically.

    Computes the supremal controllable (and, by default, nonblocking)
    sublanguage [RW87], [WR87] with BDDs [Bry86], using the fixpoint of
    Algorithm 1 in [THR24]. The supervisor language equals the one of
    :func:`ultrades.automata.monolithic_supervisor`.

    Args:
        plants: One automaton or an iterable of plant automata.
        specifications: One automaton or an iterable of specification automata.
        options: ``SymbolicSynthesisOptions`` (see :func:`synthesis_options`).
        **settings: Shortcut for :func:`synthesis_options` keywords.

    Returns:
        ``UltraDES.Symbolic.SymbolicSupervisor``.
    """
    return DeterministicFiniteAutomaton.SymbolicMonolithicSupervisor(
        _to_automaton_list(plants, "plants"),
        _to_automaton_list(specifications, "specifications"),
        _options(options, settings),
    )


def compositional_modular_supervisors(plants, specifications, options=None, return_statistics=False, **settings):
    """Synthesize nonconflicting modular supervisors with symbolic modules.

    Same strategy as :func:`ultrades.automata.compositional_modular_supervisors`
    (local modules merged on conflict, after [MMF14]) but every module and
    conflict check is symbolic.

    Returns:
        list of ``SymbolicSupervisor``, or ``(supervisors, statistics)`` when
        ``return_statistics`` is true.
    """
    supervisors, stats = DeterministicFiniteAutomaton.CompositionalModularSymbolicSupervisor(
        _to_automaton_list(plants, "plants"),
        _to_automaton_list(specifications, "specifications"),
        _options(options, settings) or SymbolicSynthesisOptions(),
        None,
    )
    supervisors = list(supervisors)
    if return_statistics:
        return supervisors, _compositional_statistics(stats)
    return supervisors


def is_conflicting(supervisors, return_reachable_states=False):
    """Check whether symbolic supervisors are conflicting.

    The supervisors must share a BDD manager, as the ones returned by one call
    of :func:`compositional_modular_supervisors` with the default
    ``share_bdd_manager_across_modules=True`` do.

    Returns:
        bool, or ``(is_conflicting, reachable_states)``.
    """
    items = List[SymbolicSupervisor]()
    for supervisor in supervisors:
        items.Add(supervisor)
    conflicting, reachable = SymbolicSupervisor.IsConflicting(items, BigInteger.Zero)
    if return_reachable_states:
        return bool(conflicting), big_integer(reachable)
    return bool(conflicting)


def component_automata(supervisor):
    """Component automata of ``supervisor``: plants first, then specifications."""
    return list(supervisor.Automata)


def events(supervisor):
    """Events of the supervisor as :class:`~ultrades.automata.PythonEvent`."""
    return [_wrap_event(e) for e in supervisor.Events]


def is_empty(supervisor):
    """``True`` if no controlled behavior exists (the initial state is not allowed)."""
    return bool(supervisor.IsEmpty)


def reachable_state_count(supervisor):
    """Number of reachable controlled states, as a Python ``int`` (0 if not computed)."""
    return big_integer(supervisor.ReachableStateCount)


def initial_state(supervisor):
    """The initial composite state as a tuple of :class:`~ultrades.automata.PythonState`."""
    return tuple(_wrap_state(q) for q in supervisor.InitialState)


def _composite(supervisor, state):
    automata = list(supervisor.Automata)
    state = list(state)
    if len(state) != len(automata):
        raise ValueError(f"a composite state needs {len(automata)} components, got {len(state)}")
    result = List[AbstractState]()
    for automaton, item in zip(automata, state):
        result.Add(_as_state(item, list(automaton.States)))
    return result


def _event(supervisor, event_like):
    if isinstance(event_like, PythonEvent):
        return event_like._to_csharp()
    if isinstance(event_like, AbstractEvent):
        return event_like
    return _as_event(event_like, list(supervisor.Events))


def is_allowed(supervisor, state):
    """``True`` if the composite ``state`` belongs to the controlled behavior."""
    return bool(supervisor.IsAllowed(_composite(supervisor, state)))


def is_reachable(supervisor, state):
    """``True`` if ``state`` is reachable under supervision (computed on demand)."""
    return bool(supervisor.IsReachable(_composite(supervisor, state)))


def is_enabled(supervisor, state, event):
    """``True`` if the supervisor allows ``event`` in the composite ``state``."""
    return bool(supervisor.IsEnabled(_composite(supervisor, state), _event(supervisor, event)))


def enabled_events(supervisor, state):
    """Events enabled by the supervisor in the composite ``state``."""
    return [_wrap_event(e) for e in supervisor.EnabledEvents(_composite(supervisor, state))]


def step(supervisor, state, event):
    """Fire ``event`` from ``state`` under supervision.

    Returns:
        The next composite state as a tuple of states, or ``None`` if the
        event is not enabled (by the plant or by the supervisor).
    """
    ok, nxt = supervisor.TryStep(_composite(supervisor, state), _event(supervisor, event), None)
    if not ok:
        return None
    return tuple(_wrap_state(q) for q in nxt)


def to_automaton(supervisor, max_states=1_000_000):
    """Expand the supervisor into an explicit automaton.

    Raises an exception if more than ``max_states`` states would be created.
    Works for ``SymbolicSupervisor`` and ``CifSymbolicSupervisor``.
    """
    return supervisor.ToDeterministicFiniteAutomaton(int(max_states))


_STATISTICS = (
    ("variable_order_used", "VariableOrderUsed", str),
    ("reachability_algorithm", "ReachabilityAlgorithm", str),
    ("automaton_order", "AutomatonOrder", list),
    ("edge_order", "EdgeOrder", list),
    ("weighted_event_span", "WeightedEventSpan", float),
    ("bdd_variables", "BddVariables", int),
    ("fixpoint_iterations", "FixpointIterations", int),
    ("image_operations", "ImageOperations", int),
    ("bdd_operation_count", "BddOperationCount", int),
    ("garbage_collections", "GarbageCollections", int),
    ("peak_allocated_bdd_nodes", "PeakAllocatedBddNodes", int),
    ("peak_used_bdd_nodes", "PeakUsedBddNodes", int),
    ("controlled_behavior_bdd_nodes", "ControlledBehaviorBddNodes", int),
    ("supervisor_bdd_nodes", "SupervisorBddNodes", int),
    ("reachable_states", "ReachableStates", big_integer),
)


def statistics(value):
    """Return synthesis statistics as a dictionary.

    Accepts a ``SymbolicSupervisor``, a ``CifSymbolicSupervisor`` or a
    ``SymbolicSynthesisStatistics`` object. Keys include the variable order
    used, Weighted Event Span [THR24], number of BDD variables, fixpoint
    iterations, image operations, BDD node peaks and reachable states.
    """
    stats = getattr(value, "Statistics", value)
    result = {}
    for key, prop, convert in _STATISTICS:
        raw = getattr(stats, prop)
        result[key] = [str(x) for x in raw] if convert is list else convert(raw)
    return result
