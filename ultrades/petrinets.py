"""Petri nets: construction, firing, structural and behavioural analysis, supervision,
diagnosis, stochastic and timed nets (UltraDES ``UltraDES.PetriNets``).

The functions above the "UltraDES 3.1.0" banner are the original wrappers;
the rest wrap the Petri net features added in UltraDES 3.1.0. Places and
transitions can usually be given as objects or by name, and markings as
``Marking`` objects, dictionaries ``{place: tokens}`` or ``(place, tokens)``
pairs (see :func:`marking_of`).
"""
import clr
from ultrades import add_ultrades_reference
add_ultrades_reference()
clr.AddReference("System.Linq")
clr.AddReference('System.Collections')

from System.Collections.Generic import List, KeyValuePair
from System import ValueTuple, UInt32

from UltraDES.PetriNets import PetriNet, Marking, Node, Place, Transition, Arc
from IPython.display import HTML, Javascript, display
from IPython.core.getipython import get_ipython
import time
from collections.abc import Mapping
import hashlib

def load_viz_js():
    script = """
        var script = document.createElement('script');
        script.src = "https://github.com/mdaines/viz.js/releases/download/v1.8.1-pre.5/viz.js";
        document.head.appendChild(script);
    """
    display(Javascript(script))


def place(name):
    return Place(name)

def transition(name):
    return Transition(name)

def _count(value, argument):
    # Preserve Python/.NET integers and numeric strings accepted by UInt32.Parse.
    try:
        return UInt32.Parse(str(value))
    except Exception as exc:
        raise ValueError(f"{argument} must be a nonnegative UInt32 integer") from exc


def marking(pairs):
    """Create a marking from (place, token count) pairs or a mapping.

    Counts must be nonnegative integers representable by UInt32.
    """
    marking_lst = List[KeyValuePair[Place, UInt32]]()
    items = pairs.items() if isinstance(pairs, Mapping) else pairs
    for index, item in enumerate(items):
        try:
            place_obj, count = item
        except (TypeError, ValueError) as exc:
            raise TypeError(f"pairs[{index}] must be (place, token count)") from exc
        if not isinstance(place_obj, Place):
            raise TypeError(f"pairs[{index}] must refer to a Place")
        marking_lst.Add(KeyValuePair[Place, UInt32](place_obj, _count(count, f"pairs[{index}] token count")))
    return Marking(marking_lst)


def petri_net(arcs, name):
    """Create a net from Arc objects or (origin, destination, weight) triples."""
    arcs_lst = List[Arc]()
    for index, item in enumerate(arcs):
        if isinstance(item, Arc):
            arcs_lst.Add(item)
            continue
        try:
            origin, destination, weight = item
        except (TypeError, ValueError) as exc:
            raise TypeError(f"arcs[{index}] must be an Arc or (origin, destination, weight)") from exc
        if not ((isinstance(origin, Place) and isinstance(destination, Transition)) or
                (isinstance(origin, Transition) and isinstance(destination, Place))):
            raise TypeError(f"arcs[{index}] must connect a Place and a Transition")
        arcs_lst.Add(Arc(origin, destination, _count(weight, f"arcs[{index}] weight")))
    return PetriNet(arcs_lst, name)

def places(P):
    return list(P.Places)

def transitions(P):
    return list(P.Transitions)

def arcs(P):
    return list(P.Arcs)

def inputs(P, b):
    return list(P.Inputs(b))

def outputs(P, b):
    return list(P.Outputs(b))

def weight(P, x, y):
    return P.Weight(x,y)  

def enabled_transitions(P, marking):
    return list(P.EnabledTransitions(marking))

def fire_transition(P, marking, transitions):
    return P.Fire(marking, transitions)

def is_siphon(P, places):
    places_lst = List[Place]()
    for p in ([places] if isinstance(places, Place) else places):
        places_lst.Add(p)

    return P.IsSiphon(places_lst)

def is_trap(P, places):
    places_lst = List[Place]()
    for p in ([places] if isinstance(places, Place) else places):
        places_lst.Add(p)

    return P.IsTrap(places_lst)

def coverability_tree(P, marking):
    return list(P.CoverabilityTree(marking))   

def coverability_graph(P, marking):
    return list(P.CoverabilityGraph(marking)) 

def reachability_tree(P, marking):
    return list(P.ReachabilityTree(marking))   

def incidence_matrix(P):
    return P.IncidenceMatrix();  

def show_petri_net(P):
    ipython = get_ipython()
    shell_type = ipython.__class__.__name__ if ipython is not None else None
    
    if shell_type == 'Shell':
        timestamp = str(time.time())
        hash_obj = hashlib.md5(timestamp.encode())
        div_id = "out_" + hash_obj.hexdigest()

        htmlContent = f'''
        <div id="{div_id}"></div>
        <script>
            let targetDiv = document.querySelector("#{div_id}");
            const renderPetriNet = () => {{
                targetDiv.innerHTML = Viz(`{P.ToDotCode().replace("rankdir=TB", "rankdir=LR")}`, 'svg');
            }};
            if (typeof Viz === "undefined") {{
                const script = document.createElement("script");
                script.src = "https://github.com/mdaines/viz.js/releases/download/v1.8.1-pre.5/viz.js";
                script.onload = renderPetriNet;
                document.head.appendChild(script);
            }} else {{
                renderPetriNet();
            }}
        </script>
        '''

        return display(HTML(htmlContent))
    else:
        timestamp = str(time.time())
        hash_obj = hashlib.md5(timestamp.encode())
        div_id = "out_" + hash_obj.hexdigest()

        display(HTML(f'<div id="{div_id}"></div>'))

        code = f'''
        let targetDiv = document.querySelector("#{div_id}");
        const renderPetriNet = () => {{
            targetDiv.innerHTML = Viz(`{P.ToDotCode().replace("rankdir=TB", "rankdir=LR")}`, 'svg');
        }};
        if (typeof Viz === "undefined") {{
            const script = document.createElement("script");
            script.src = "https://github.com/mdaines/viz.js/releases/download/v1.8.1-pre.5/viz.js";
            script.onload = renderPetriNet;
            document.head.appendChild(script);
        }} else {{
            renderPetriNet();
        }}'''

        return Javascript(code)



# =====================================================================
# UltraDES 3.1.0: Petri net analysis, supervision, diagnosis and timing
# =====================================================================
#
# References cited in the docstrings below:
#   [Mur89] T. Murata, "Petri nets: Properties, analysis and applications",
#           Proc. IEEE 77(4), 541-580, 1989. doi:10.1109/5.24143
#   [DE95]  J. Desel and J. Esparza, "Free Choice Petri Nets", Cambridge
#           University Press, 1995. doi:10.1017/CBO9780511526558
#   [MS82]  J. Martinez and M. Silva, "A simple and fast algorithm to obtain
#           all invariants of a generalised Petri net", Application and
#           Theory of Petri Nets, IFB 52, Springer, 1982.
#           doi:10.1007/978-3-642-68353-4_47
#   [CS91]  J. M. Colom and M. Silva, "Convex geometry and semiflows in P/T
#           nets", LNCS 483, 79-112, 1991. doi:10.1007/3-540-53863-1_22
#   [KM69]  R. M. Karp and R. E. Miller, "Parallel program schemata",
#           J. Comput. Syst. Sci. 3(2), 147-195, 1969.
#           doi:10.1016/S0022-0000(69)80011-5
#   [Fin93] A. Finkel, "The minimal coverability graph for Petri nets",
#           LNCS 674, 210-243, 1993. doi:10.1007/3-540-56689-9_45
#   [RS13]  P.-A. Reynier and F. Servais, "Minimal coverability set for Petri
#           nets: Karp and Miller algorithm with pruning", Fundamenta
#           Informaticae 122(1-2), 1-30, 2013. doi:10.3233/FI-2013-781
#   [GDS92] A. Giua, F. DiCesare and M. Silva, "Generalized mutual exclusion
#           constraints on nets with uncontrollable transitions", IEEE SMC,
#           974-979, 1992. doi:10.1109/ICSMC.1992.271666
#   [YMLA96] K. Yamalidou, J. Moody, M. Lemmon and P. Antsaklis, "Feedback
#           control of Petri nets based on place invariants", Automatica
#           32(1), 15-28, 1996. doi:10.1016/0005-1098(95)00103-4
#   [MA00]  J. O. Moody and P. J. Antsaklis, "Petri net supervisors for DES
#           with uncontrollable and unobservable transitions", IEEE TAC
#           45(3), 462-476, 2000. doi:10.1109/9.847725
#   [IA06]  M. V. Iordache and P. J. Antsaklis, "Supervisory Control of
#           Concurrent Systems: A Petri Net Structural Approach",
#           Birkhauser, 2006. doi:10.1007/0-8176-4488-1
#   [CGS10] M. P. Cabasino, A. Giua and C. Seatzu, "Fault detection for
#           discrete event systems using Petri nets with unobservable
#           transitions", Automatica 46(9), 1531-1539, 2010.
#           doi:10.1016/j.automatica.2010.06.013
#   [CGPS11] M. P. Cabasino, A. Giua, M. Pocci and C. Seatzu, "Discrete event
#           diagnosis using labeled Petri nets. An application to
#           manufacturing systems", Control Eng. Practice 19(9), 989-1001,
#           2011. doi:10.1016/j.conengprac.2010.12.010
#   [ECM95] J. Ezpeleta, J. M. Colom and J. Martinez, "A Petri net based
#           deadlock prevention policy for flexible manufacturing systems",
#           IEEE Trans. Robot. Autom. 11(2), 173-184, 1995.
#           doi:10.1109/70.370500
#   [AM95]  M. Ajmone Marsan, G. Balbo, G. Conte, S. Donatelli and
#           G. Franceschinis, "Modelling with Generalized Stochastic Petri
#           Nets", Wiley, 1995.
#   [Ste94] W. J. Stewart, "Introduction to the Numerical Solution of Markov
#           Chains", Princeton University Press, 1994.
#   [BCOQ92] F. Baccelli, G. Cohen, G. J. Olsder and J.-P. Quadrat,
#           "Synchronization and Linearity", Wiley, 1992.
#   [CL08]  C. G. Cassandras and S. Lafortune, "Introduction to Discrete
#           Event Systems", 2nd ed., Springer, 2008.
#           doi:10.1007/978-0-387-68612-7

from typing import Any as _Any, Callable as _Callable, Dict as _Dict, Iterable as _Iterable
from typing import List as _List, Optional as _Optional, Sequence as _Sequence, Tuple as _Tuple

from System import Array as _Array, Boolean as _Boolean, Double as _Double, Int32 as _Int32  # noqa: E402
from System.Collections.Generic import Dictionary as _Dictionary  # noqa: E402
from System.Collections.Generic import IReadOnlyCollection as _IReadOnlyCollection  # noqa: E402

from UltraDES import AbstractEvent as _AbstractEvent  # noqa: E402
from UltraDES.PetriNets import (  # noqa: E402
    AdmissibleGmecResult,
    ExtendedPetriNet,
    Gmec,
    IncidenceMatrices,
    InhibitorArc,
    LabeledPetriNet,
    LivenessLevel,
    MonitorResult,
    NetClass,
    PetriCoverabilityGraph,
    PetriNetBuilder,
    PetriNetSystem,
    PetriReachabilityGraph,
    PlaceInvariant,
    ResetArc,
    S3prNet,
    S3prPreventionResult,
    StateEquationResult,
    TimedEventGraph,
    TransitionInvariant,
)
from UltraDES.PetriNets.Diagnosis import (  # noqa: E402
    BasisMarking,
    BasisMarkingDiagnoser,
    BasisMarkingObserver,
    BasisReachabilityGraph,
    DiagnosisState,
)
from UltraDES.PetriNets.Stochastic import (  # noqa: E402
    ContinuousTimeMarkovChain,
    GeneralizedStochasticPetriNet,
    GspnSolution,
    GspnSolverMethod,
    GspnSolverOptions,
)

from ultrades._interop import (  # noqa: E402
    as_iterable as _as_iterable,
    func as _func,
    matrix_to_lists as _matrix_to_lists,
    name_of as _name_of,
    net_array as _net_array,
    net_dict as _net_dict,
    net_list as _net_list,
    to_dict as _to_dict,
    to_list as _to_list,
    uint as _uint,
    unwrap as _unwrap,
)

#: Default bound on explored markings (as in the C# API).
DEFAULT_MAX_MARKINGS = 1_000_000

_NET_CLASS_NAMES = (
    "Ordinary", "Pure", "StateMachine", "MarkedGraph", "FreeChoice", "ExtendedFreeChoice",
    "AsymmetricChoice", "Conservative", "Consistent",
)


# --- names, places, transitions and markings -------------------------------
def _net_of(obj: _Any) -> _Any:
    """The underlying ``PetriNet`` of a net-like object (system, labelled, extended, ...)."""

    obj = _unwrap(obj)
    for attribute in ("Net", "BaseNet"):
        try:
            inner = getattr(obj, attribute)
        except Exception:
            continue
        if inner is not None and not isinstance(inner, str):
            return inner
    return obj


def place_map(net: _Any) -> _Dict[str, _Any]:
    """``{name: Place}`` for the places of ``net``."""

    return {_name_of(p): p for p in _net_of(net).Places}


def transition_map(net: _Any) -> _Dict[str, _Any]:
    """``{name: Transition}`` for the transitions of ``net``."""

    return {_name_of(t): t for t in _net_of(net).Transitions}


def get_place(net: _Any, place: _Any) -> _Any:
    """Resolve ``place`` (a ``Place`` or a place name) in ``net``."""

    place = _unwrap(place)
    if isinstance(place, Place):
        return place
    if net is None:
        return Place(str(place))
    try:
        return place_map(net)[str(place)]
    except KeyError:
        raise ValueError(f"Unknown place '{place}'") from None


def get_transition(net: _Any, transition: _Any) -> _Any:
    """Resolve ``transition`` (a ``Transition`` or a transition name) in ``net``."""

    transition = _unwrap(transition)
    if isinstance(transition, Transition):
        return transition
    if net is None:
        return Transition(str(transition))
    try:
        return transition_map(net)[str(transition)]
    except KeyError:
        raise ValueError(f"Unknown transition '{transition}'") from None


def _places(net: _Any, places: _Any):
    return _net_list(Place, places, lambda p: get_place(net, p))


def _transitions(net: _Any, transitions: _Any):
    return _net_list(Transition, transitions, lambda t: get_transition(net, t))


def builder(name: str = "") -> _Any:
    """A fluent ``PetriNetBuilder`` (``.Place(name)``, ``.Transition(name)``,
    ``.Arc(from, to, weight=1)``, ``.Build()``).

    Arcs given by name create places/transitions on demand: a name declared
    with ``.Place`` is a place, any other arc end is a transition (P/T nets,
    [Mur89, Section II]).
    """

    return PetriNetBuilder(name)


def build(name: str, arcs: _Iterable[_Sequence[_Any]], places: _Iterable[str] = ()) -> _Any:
    """Build a ``PetriNet`` from names: ``arcs`` are ``(from, to)`` or ``(from, to, weight)``.

    ``places`` lists the names that are places; every other name in ``arcs``
    must be a transition unless it is already declared. Example::

        net = build("mutex", [("idle", "enter"), ("enter", "busy"),
                              ("busy", "leave"), ("leave", "idle")],
                    places=["idle", "busy"])
    """

    b = PetriNetBuilder(name)
    for place_name in places:
        b.Place(str(place_name))
    for index, arc in enumerate(arcs):
        arc = tuple(arc)
        if len(arc) == 2:
            origin, target, weight = arc[0], arc[1], 1
        elif len(arc) == 3:
            origin, target, weight = arc
        else:
            raise TypeError(f"arcs[{index}] must be (from, to) or (from, to, weight)")
        origin, target = _unwrap(origin), _unwrap(target)
        if isinstance(origin, str) and isinstance(target, str):
            b.Arc(origin, target, _uint(weight, f"arcs[{index}] weight"))
        else:
            b.Arc(origin, target, _uint(weight, f"arcs[{index}] weight"))
    return b.Build()


def marking_of(value: _Any, net: _Any = None) -> _Any:
    """Create a ``Marking`` (``Marking.Of``) from flexible input.

    ``value`` can be a ``Marking``, a mapping ``{place: tokens}`` or a sequence of
    ``(place, tokens)`` pairs. Places can be ``Place`` objects or names; names are
    resolved in ``net`` when given (otherwise new places with that name are
    created, which compare equal by name). Places not listed have 0 tokens.
    """

    value = _unwrap(value)
    if isinstance(value, Marking):
        return value
    items = value.items() if isinstance(value, Mapping) else value
    pairs = []
    for index, item in enumerate(items):
        try:
            place_obj, count = item
        except (TypeError, ValueError) as exc:
            raise TypeError(f"marking[{index}] must be (place, tokens)") from exc
        pairs.append((get_place(net, place_obj), _uint(count, f"marking[{index}] tokens")))
    entry = ValueTuple[Place, UInt32]
    return Marking.Of(_Array[entry]([entry(p, c) for p, c in pairs]))


def marking_with(marking: _Any, place: _Any, tokens: _Optional[int], net: _Any = None) -> _Any:
    """Copy of ``marking`` with ``tokens`` in ``place`` (``Marking.With``; ``None`` = omega)."""

    marking = marking_of(marking, net)
    count = None if tokens is None else _uint(tokens, "tokens")
    return marking.With(get_place(net, place), count)


def tokens(marking: _Any, place: _Any) -> _Optional[int]:
    """Tokens of ``place`` (object or name) in ``marking``; ``None`` stands for omega."""

    marking = _unwrap(marking)
    value = marking[str(place)] if isinstance(place, str) else marking[_unwrap(place)]
    return None if value is None else int(value)


def marking_to_dict(marking: _Any, include_zeros: bool = False) -> _Dict[str, _Optional[int]]:
    """``{place name: tokens}`` of a marking (omega entries map to ``None``).

    Empty places are left out unless ``include_zeros`` is true, so the result
    does not depend on whether the marking stores zeros explicitly.
    """

    result = {}
    for pair in _unwrap(marking):
        value = pair.Value
        if value is not None and int(value) == 0 and not include_zeros:
            continue
        result[_name_of(pair.Key)] = None if value is None else int(value)
    return result


def has_omega(marking: _Any) -> bool:
    """Whether a (coverability) marking has an omega entry."""

    return bool(_unwrap(marking).HasOmega)


def token_count(marking: _Any) -> _Optional[int]:
    """Total number of tokens, or ``None`` if some entry is omega."""

    value = _unwrap(marking).TokenCount
    return None if value is None else int(value)


def format_marking(marking: _Any, fmt: str = "") -> str:
    """``Marking.ToString(format)``; e.g. ``"R"`` gives the round-trippable form."""

    return str(_unwrap(marking).ToString(fmt, None))


def is_enabled(net: _Any, marking: _Any, transition: _Any) -> bool:
    """Whether ``transition`` is enabled at ``marking`` [Mur89, Section II]."""

    net = _unwrap(net)
    return bool(net.IsEnabled(marking_of(marking, net), get_transition(net, transition)))


def try_fire(net: _Any, marking: _Any, transition: _Any) -> _Optional[_Any]:
    """The marking reached by firing ``transition``, or ``None`` when it is disabled."""

    net = _unwrap(net)
    ok, nxt = net.TryFire(marking_of(marking, net), get_transition(net, transition), None)
    return nxt if ok else None


def fire(net: _Any, marking: _Any, *transitions: _Any) -> _Any:
    """Fire a sequence of transitions (objects or names); raises if one is disabled."""

    net = _unwrap(net)
    if len(transitions) == 1 and isinstance(transitions[0], (list, tuple)):
        transitions = tuple(transitions[0])
    current = marking_of(marking, net)
    for t in transitions:
        current = net.Fire(current, get_transition(net, t))
    return current


# --- structure: incidence, invariants, siphons, classification --------------
def incidence(net: _Any) -> _Any:
    """``IncidenceMatrices`` (``Places``, ``Transitions``, ``Pre``, ``Post``, ``C = Post - Pre``) [Mur89, IV-B]."""

    return _unwrap(net).Incidence()


def incidence_matrices(net: _Any) -> _Dict[str, _Any]:
    """Incidence data as plain Python: ``places``, ``transitions`` (names) and the
    integer matrices ``pre``, ``post`` and ``C`` (rows = places, columns = transitions)."""

    inc = incidence(net)
    return {
        "places": [_name_of(p) for p in inc.Places],
        "transitions": [_name_of(t) for t in inc.Transitions],
        "pre": _matrix_to_lists(inc.Pre, int),
        "post": _matrix_to_lists(inc.Post, int),
        "C": _matrix_to_lists(inc.C, int),
    }


def place_invariants(net: _Any, max_rows: int = 100_000) -> _List[_Any]:
    """Minimal-support nonnegative P-semiflows ``y >= 0, y^T C = 0`` (Martinez-Silva / Farkas [MS82], [CS91]).

    Each item is a ``PlaceInvariant``; see :func:`invariant_weights` and
    :func:`evaluate_invariant` (the weighted token sum is constant over all
    reachable markings [Mur89, IV-B]).
    """

    return _to_list(_unwrap(net).PlaceInvariants(_Int32(max_rows)))


def transition_invariants(net: _Any, max_rows: int = 100_000) -> _List[_Any]:
    """Minimal-support nonnegative T-semiflows ``C x = 0, x >= 0`` [MS82], [CS91]."""

    return _to_list(_unwrap(net).TransitionInvariants(_Int32(max_rows)))


def invariant_weights(invariant: _Any) -> _Dict[str, int]:
    """``{place or transition name: weight}`` of a P- or T-invariant (its support)."""

    return _to_dict(_unwrap(invariant).Weights, key=_name_of, value=int)


def evaluate_invariant(invariant: _Any, marking: _Any) -> int:
    """Weighted token sum ``y^T M`` of a place invariant (or a GMEC) at ``marking``."""

    return int(_unwrap(invariant).Evaluate(marking_of(marking)))


def is_conservative(net: _Any) -> bool:
    """Whether a positive P-invariant covers every place [Mur89, IV-B]."""

    return bool(_unwrap(net).IsConservative())


def is_consistent(net: _Any) -> bool:
    """Whether a positive T-invariant covers every transition [Mur89, IV-B]."""

    return bool(_unwrap(net).IsConsistent())


def is_covered_by_place_invariants(net: _Any) -> bool:
    """Whether every place is in the support of some P-invariant."""

    return bool(_unwrap(net).IsCoveredByPlaceInvariants())


def is_covered_by_transition_invariants(net: _Any) -> bool:
    """Whether every transition is in the support of some T-invariant."""

    return bool(_unwrap(net).IsCoveredByTransitionInvariants())


def is_structurally_bounded(net: _Any) -> bool:
    """Whether the net is bounded for every initial marking (``y > 0, y^T C <= 0``) [Mur89, IV-B]."""

    return bool(_unwrap(net).IsStructurallyBounded())


def is_repetitive(net: _Any) -> bool:
    """Whether some firing sequence can be repeated forever (``C x >= 0, x > 0``) [Mur89, IV-B]."""

    return bool(_unwrap(net).IsRepetitive())


def minimal_siphons(net: _Any, max_siphons: int = 100_000) -> _List[_List[_Any]]:
    """Minimal siphons (sets ``S`` with ``•S ⊆ S•``) [Mur89, VI-B], each a list of places."""

    return [_to_list(s) for s in _unwrap(net).MinimalSiphons(_Int32(max_siphons))]


def minimal_traps(net: _Any, max_traps: int = 100_000) -> _List[_List[_Any]]:
    """Minimal traps (sets ``Q`` with ``Q• ⊆ •Q``) [Mur89, VI-B], each a list of places."""

    return [_to_list(s) for s in _unwrap(net).MinimalTraps(_Int32(max_traps))]


def empty_siphons(net: _Any, marking: _Any) -> _List[_List[_Any]]:
    """Minimal siphons that are empty at ``marking`` (a dead marking always has one)."""

    net = _unwrap(net)
    return [_to_list(s) for s in net.EmptySiphons(marking_of(marking, net))]


def is_commoner_satisfied(net: _Any, marking: _Any) -> bool:
    """Commoner's property: every minimal siphon contains a trap marked at ``marking`` [DE95, Ch. 4]."""

    net = _unwrap(net)
    return bool(net.IsCommonerSatisfied(marking_of(marking, net)))


def state_equation(net: _Any, m0: _Any, target: _Any, max_nodes: _Optional[int] = None) -> _Any:
    """Solve the state equation ``M = M0 + C x``, ``x >= 0`` integer [Mur89, IV-B].

    Returns a ``StateEquationResult`` with ``IsFeasible``, ``IsConclusive`` and
    ``FiringCountVector``. Infeasibility proves that ``target`` is unreachable;
    feasibility is only a necessary condition.
    """

    net = _unwrap(net)
    if max_nodes is None:
        return net.SatisfiesStateEquation(marking_of(m0, net), marking_of(target, net))
    return net.SatisfiesStateEquation(marking_of(m0, net), marking_of(target, net), _Int32(max_nodes))


def firing_count_vector(result: _Any) -> _Dict[str, int]:
    """``{transition name: count}`` of a feasible ``StateEquationResult``."""

    return _to_dict(_unwrap(result).FiringCountVector, key=_name_of, value=int)


def classify(net: _Any) -> _List[str]:
    """Structural classes of ``net`` (names of the ``NetClass`` flags) [Mur89, IV-A], [DE95].

    Possible names: Ordinary, Pure, StateMachine, MarkedGraph, FreeChoice,
    ExtendedFreeChoice, AsymmetricChoice, Conservative, Consistent.
    """

    flags = _unwrap(net).Classify()
    return [name for name in _NET_CLASS_NAMES if flags.HasFlag(getattr(NetClass, name))]


def is_ordinary(net: _Any) -> bool:
    """All arc weights are 1."""

    return bool(_unwrap(net).IsOrdinary())


def is_pure(net: _Any) -> bool:
    """No self-loops (no place is both input and output of a transition)."""

    return bool(_unwrap(net).IsPure())


def is_state_machine(net: _Any) -> bool:
    """Ordinary and every transition has exactly one input and one output place [Mur89, IV-A]."""

    return bool(_unwrap(net).IsStateMachine())


def is_marked_graph(net: _Any) -> bool:
    """Ordinary and every place has exactly one input and one output transition [Mur89, IV-A]."""

    return bool(_unwrap(net).IsMarkedGraph())


def is_free_choice(net: _Any) -> bool:
    """Free-choice net [Mur89, IV-A], [DE95]."""

    return bool(_unwrap(net).IsFreeChoice())


def is_extended_free_choice(net: _Any) -> bool:
    """Extended free-choice net [DE95]."""

    return bool(_unwrap(net).IsExtendedFreeChoice())


def is_asymmetric_choice(net: _Any) -> bool:
    """Asymmetric-choice net [Mur89, IV-A]."""

    return bool(_unwrap(net).IsAsymmetricChoice())


# --- behaviour: reachability, coverability, boundedness, liveness -------------
def reachability_graph(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Any:
    """Reachability graph from ``m0`` (``PetriReachabilityGraph``) [Mur89, IV-A].

    Raises ``StateSpaceLimitExceededException`` beyond ``max_markings`` (use
    :func:`minimal_coverability_graph` for unbounded nets). The graph has
    ``Markings``, ``Edges``, ``MarkingCount``, ``EdgeCount`` and is itself a
    deterministic transition system (works with :mod:`ultrades.systems`).
    """

    net = _unwrap(net)
    return net.ReachabilityGraph(marking_of(m0, net), _Int32(max_markings))


def try_reachability_graph(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Optional[_Any]:
    """Like :func:`reachability_graph` but returns ``None`` instead of raising at the limit."""

    net = _unwrap(net)
    ok, graph = net.TryReachabilityGraph(marking_of(m0, net), _Int32(max_markings), None)
    return graph if ok else None


def minimal_coverability_graph(net: _Any, m0: _Any) -> _Any:
    """Minimal coverability graph (Karp-Miller with pruning [KM69], [Fin93], [RS13]).

    Always finite; omega (``None`` in :func:`marking_to_dict`) marks unbounded
    places. Returns a ``PetriCoverabilityGraph`` (``Markings``, ``Edges``,
    ``IsBounded``, ``Bound(place)``, ``Covers(m)``).
    """

    net = _unwrap(net)
    return net.MinimalCoverabilityGraph(marking_of(m0, net))


def graph_markings(graph: _Any) -> _List[_Any]:
    """Markings of a reachability or coverability graph."""

    return _to_list(_unwrap(graph).Markings)


def graph_edges(graph: _Any) -> _List[_Tuple[_Any, _Any, _Any]]:
    """Edges ``(marking, transition, marking)`` of a reachability or coverability graph."""

    return [(e.Item1, e.Item2, e.Item3) for e in _unwrap(graph).Edges]


def is_bounded(net: _Any, m0: _Any) -> bool:
    """Whether every place is bounded from ``m0`` (decided on the coverability graph) [Mur89, V-A]."""

    net = _unwrap(net)
    return bool(net.IsBounded(marking_of(m0, net)))


def is_safe(net: _Any, m0: _Any) -> bool:
    """Whether the net is 1-bounded from ``m0``."""

    net = _unwrap(net)
    return bool(net.IsSafe(marking_of(m0, net)))


def is_k_bounded(net: _Any, m0: _Any, k: int) -> bool:
    """Whether no place ever holds more than ``k`` tokens from ``m0``."""

    net = _unwrap(net)
    return bool(net.IsKBounded(marking_of(m0, net), _uint(k, "k")))


def bound(net: _Any, m0: _Any, place: _Any = None) -> _Optional[int]:
    """Largest token count of ``place`` (or of any place) from ``m0``; ``None`` if unbounded."""

    net = _unwrap(net)
    m0 = marking_of(m0, net)
    value = net.Bound(m0) if place is None else net.Bound(m0, get_place(net, place))
    return None if value is None else int(value)


def liveness(net: _Any, m0: _Any, transition: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> str:
    """Murata's liveness level of ``transition`` from ``m0`` [Mur89, IV-C].

    Returns the ``LivenessLevel`` name: ``"L0Dead"``, ``"L1"``, ``"L2"``,
    ``"L3"``, ``"L4Live"`` or ``"Unknown"`` (unbounded nets where the level
    cannot be decided).
    """

    net = _unwrap(net)
    return str(net.Liveness(marking_of(m0, net), get_transition(net, transition), _Int32(max_markings)))


def liveness_levels(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Dict[str, str]:
    """``{transition name: liveness level name}`` for every transition (see :func:`liveness`)."""

    net = _unwrap(net)
    return _to_dict(net.LivenessLevels(marking_of(m0, net), _Int32(max_markings)), key=_name_of, value=str)


def is_live(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Optional[bool]:
    """Whether every transition is L4-live from ``m0``; ``None`` when undecidable here."""

    net = _unwrap(net)
    return net.IsLive(marking_of(m0, net), _Int32(max_markings))


def is_deadlock_free(net: _Any, m0: _Any, max_markings: _Optional[int] = None) -> _Optional[bool]:
    """Whether no reachable marking is dead; ``None`` when undecidable here."""

    net = _unwrap(net)
    if max_markings is None:
        return net.IsDeadlockFree(marking_of(m0, net))
    return net.IsDeadlockFree(marking_of(m0, net), _Int32(max_markings))


def is_reversible(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Optional[bool]:
    """Whether ``m0`` is reachable from every reachable marking [Mur89, IV-D]."""

    net = _unwrap(net)
    return net.IsReversible(marking_of(m0, net), _Int32(max_markings))


def deadlocks(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _List[_Any]:
    """Reachable dead markings (no transition enabled)."""

    net = _unwrap(net)
    return _to_list(net.Deadlocks(marking_of(m0, net), _Int32(max_markings)))


def home_markings(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _List[_Any]:
    """Home markings: reachable from every reachable marking [Mur89, IV-D]."""

    net = _unwrap(net)
    return _to_list(net.HomeMarkings(marking_of(m0, net), _Int32(max_markings)))


def petri_system(net: _Any, m0: _Any, final_markings: _Any = None, name: _Optional[str] = None) -> _Any:
    """A ``PetriNetSystem``: ``net`` with initial marking ``m0`` (and optional final markings).

    It implements ``IDeterministicTransitionSystem<Marking, Transition>``, so it
    works with :mod:`ultrades.pipes` (``start(system) | t1 | t2``) and
    :mod:`ultrades.systems`.
    """

    net = _unwrap(net)
    finals = None if final_markings is None else _net_list(Marking, final_markings, lambda m: marking_of(m, net))
    return net.WithInitialMarking(marking_of(m0, net), finals, name)


# --- extended nets -----------------------------------------------------------
def inhibitor_arc(place: _Any, transition: _Any, threshold: int = 1, net: _Any = None) -> _Any:
    """Inhibitor arc: ``transition`` is disabled while ``place`` has at least ``threshold`` tokens."""

    return InhibitorArc(get_place(net, place), get_transition(net, transition), _uint(threshold, "threshold"))


def reset_arc(transition: _Any, place: _Any, net: _Any = None) -> _Any:
    """Reset arc: firing ``transition`` empties ``place``."""

    return ResetArc(get_transition(net, transition), get_place(net, place))


def extended_petri_net(base: _Any, inhibitor_arcs: _Iterable[_Any] = (), reset_arcs: _Iterable[_Any] = (),
                       capacities: _Optional[_Any] = None, name: _Optional[str] = None) -> _Any:
    """``ExtendedPetriNet``: ``base`` plus inhibitor arcs, reset arcs and place capacities.

    Inhibitor and reset arcs can be ``InhibitorArc``/``ResetArc`` objects or
    tuples ``(place, transition[, threshold])`` and ``(transition, place)``.
    ``capacities`` maps places to their maximum token count. Reachability is
    still decidable for bounded state spaces; such nets are Turing-powerful in
    general [Mur89, Section IX].
    """

    base = _unwrap(base)

    def _inh(item):
        if isinstance(item, InhibitorArc):
            return item
        return inhibitor_arc(*item, net=base) if len(item) < 4 else inhibitor_arc(*item)

    def _rst(item):
        if isinstance(item, ResetArc):
            return item
        return reset_arc(item[0], item[1], net=base)

    caps = _net_dict(Place, UInt32, capacities, key=lambda p: get_place(base, p), value=lambda v: _uint(v, "capacity"))
    return ExtendedPetriNet(
        base,
        _net_list(InhibitorArc, inhibitor_arcs, _inh),
        _net_list(ResetArc, reset_arcs, _rst),
        caps,
        name,
    )


def reachable_markings(net: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _List[_Any]:
    """Reachable markings of an ``ExtendedPetriNet`` (or any net) from ``m0``."""

    net = _unwrap(net)
    if isinstance(net, ExtendedPetriNet):
        return _to_list(net.Reachable(marking_of(m0, net), _Int32(max_markings)))
    return graph_markings(reachability_graph(net, m0, max_markings))


def with_complementary_places(net: _Any, capacities: _Any, m0: _Any) -> _Tuple[_Any, _Any]:
    """Enforce place capacities by complementary places [Mur89, IV-A]; returns ``(net, m0)``."""

    net = _unwrap(net)
    caps = _net_dict(Place, UInt32, capacities, key=lambda p: get_place(net, p), value=lambda v: _uint(v, "capacity"))
    result, m0c = net.WithComplementaryPlaces(caps, marking_of(m0, net), None)
    return result, m0c


# --- labelled nets ------------------------------------------------------------
def labeled_petri_net(net: _Any, labels: _Any, initial_marking: _Any, final_markings: _Any = None,
                      name: _Optional[str] = None) -> _Any:
    """``LabeledPetriNet``: transitions labelled by UltraDES events [CL08, 4.2].

    ``labels`` maps transitions (objects or names) to events (C# events or
    :class:`ultrades.automata.PythonEvent`); unlabelled transitions are silent
    (unobservable). With ``final_markings`` the marked language is defined.
    """

    net = _unwrap(net)
    label_map = _net_dict(Transition, _AbstractEvent, labels, key=lambda t: get_transition(net, t), value=_unwrap)
    finals = None if final_markings is None else _net_list(Marking, final_markings, lambda m: marking_of(m, net))
    return LabeledPetriNet(net, label_map, marking_of(initial_marking, net), finals, name)


def label(labeled_net: _Any, transition: _Any) -> _Any:
    """Event label of ``transition`` (``None`` for silent transitions)."""

    labeled_net = _unwrap(labeled_net)
    from ultrades._interop import py_value

    return py_value(labeled_net.Label(get_transition(labeled_net.Net, transition)))


def transitions_labelled(labeled_net: _Any, event: _Any) -> _List[_Any]:
    """Transitions labelled by ``event``."""

    return _to_list(_unwrap(labeled_net).TransitionsLabelled(_unwrap(event)))


# --- GMEC supervision -----------------------------------------------------------
def gmec(weights: _Any, bound_value: int, net: _Any = None) -> _Any:
    """Generalized mutual exclusion constraint ``sum_p L[p] M(p) <= B`` [GDS92].

    ``weights`` maps places (objects or names, resolved in ``net``) to integer
    coefficients.
    """

    return Gmec(_net_dict(Place, _Int32, weights, key=lambda p: get_place(net, p), value=lambda v: _Int32(int(v))), _Int32(bound_value))


def gmec_is_satisfied(constraint: _Any, marking: _Any) -> bool:
    """Whether ``marking`` satisfies the GMEC."""

    return bool(_unwrap(constraint).IsSatisfiedBy(marking_of(marking)))


def add_monitors(net: _Any, m0: _Any, *constraints: _Any) -> _Any:
    """Monitor places that enforce GMECs by place invariants [YMLA96], [MA00].

    Returns a ``MonitorResult`` with ``ControlledNet``,
    ``ControlledInitialMarking``, ``MonitorPlaces`` and ``IsAdmissible(...)``.
    The construction is maximally permissive when the constraints are
    admissible (no monitor arc inhibits an uncontrollable transition).
    """

    net = _unwrap(net)
    if len(constraints) == 1 and isinstance(constraints[0], (list, tuple)):
        constraints = tuple(constraints[0])
    return net.AddMonitors(marking_of(m0, net), _net_list(Gmec, constraints))


def is_admissible(result: _Any, uncontrollable: _Iterable[_Any], unobservable: _Optional[_Iterable[_Any]] = None) -> bool:
    """Whether the monitors of a ``MonitorResult`` never disable uncontrollable or read
    unobservable transitions [MA00]."""

    result = _unwrap(result)
    net = result.ControlledNet
    unobs = None if unobservable is None else _transitions(net, unobservable)
    return bool(result.IsAdmissible(_transitions(net, uncontrollable), unobs))


def make_admissible(net: _Any, m0: _Any, constraint: _Any, uncontrollable: _Iterable[_Any],
                    unobservable: _Optional[_Iterable[_Any]] = None, max_nodes: _Optional[int] = None) -> _Any:
    """Transform a GMEC into an admissible one (Moody-Antsaklis [MA00], [IA06]).

    Returns an ``AdmissibleGmecResult``: ``IsFound``, ``AdmissibleConstraint``,
    ``R1``, ``R2``, ``IsConclusive`` and ``Supervise()`` (the monitor solution).
    """

    net = _unwrap(net)
    unobs = None if unobservable is None else _transitions(net, unobservable)
    if max_nodes is None:
        return net.MakeAdmissible(marking_of(m0, net), _unwrap(constraint), _transitions(net, uncontrollable), unobs)
    return net.MakeAdmissible(marking_of(m0, net), _unwrap(constraint), _transitions(net, uncontrollable), unobs,
                              _Int32(max_nodes))


def add_admissible_monitors(net: _Any, m0: _Any, uncontrollable: _Iterable[_Any],
                            unobservable: _Optional[_Iterable[_Any]], *constraints: _Any) -> _Any:
    """:func:`make_admissible` for every constraint, then :func:`add_monitors` [MA00]."""

    net = _unwrap(net)
    if len(constraints) == 1 and isinstance(constraints[0], (list, tuple)):
        constraints = tuple(constraints[0])
    unobs = _transitions(net, unobservable or [])
    return net.AddAdmissibleMonitors(marking_of(m0, net), _transitions(net, uncontrollable), unobs,
                                     _net_list(Gmec, constraints))


# --- diagnosis ---------------------------------------------------------------------
def basis_marking_diagnoser(labeled_net: _Any, fault_classes: _Any) -> _Any:
    """Basis-marking diagnoser of a labelled net with unobservable fault transitions [CGS10], [CGPS11].

    ``fault_classes`` maps a class name to its fault transitions (objects or
    names). Transitions without a label are unobservable.
    """

    labeled_net = _unwrap(labeled_net)
    net = labeled_net.Net
    classes = _Dictionary[str, _IReadOnlyCollection[Transition]]()
    for name, transitions in (fault_classes.items() if isinstance(fault_classes, Mapping) else fault_classes):
        classes[str(name)] = _net_list(Transition, transitions, lambda t: get_transition(net, t))
    return BasisMarkingDiagnoser(labeled_net, classes)


def _events(word: _Iterable[_Any]):
    return _net_list(_AbstractEvent, word, _unwrap)


def diagnose(diagnoser: _Any, observed_word: _Iterable[_Any]) -> _Dict[str, str]:
    """``{fault class: diagnosis state}`` after observing ``observed_word`` [CGS10].

    States: ``"NoFault"``, ``"FaultPossible"`` (uncertain, fault in some explanation
    of the basis reachability graph), ``"FaultUncertain"`` and ``"FaultCertain"``.
    Works on a diagnoser and on a ``BasisReachabilityGraph``.
    """

    return _to_dict(_unwrap(diagnoser).Diagnose(_events(observed_word)), value=str)


def consistent_basis_markings(diagnoser: _Any, observed_word: _Iterable[_Any]) -> _List[_Any]:
    """Basis markings (with their justifications) consistent with ``observed_word`` [CGS10]."""

    return _to_list(_unwrap(diagnoser).ConsistentBasisMarkings(_events(observed_word)))


def minimal_explanations(diagnoser: _Any, marking: _Any, transition: _Any) -> _List[_Dict[str, int]]:
    """Minimal explanations (unobservable firing vectors) enabling ``transition`` at ``marking`` [CGS10]."""

    diagnoser = _unwrap(diagnoser)
    net = diagnoser.Net.Net
    explanations = diagnoser.MinimalExplanations(marking_of(marking, net), get_transition(net, transition))
    return [_to_dict(e, key=_name_of, value=int) for e in explanations]


def diagnosis_observer(diagnoser: _Any) -> _Any:
    """Online ``BasisMarkingObserver``: call :func:`observe` per event, then :func:`observer_diagnosis`."""

    return _unwrap(diagnoser).CreateObserver()


def observe(observer: _Any, event: _Any) -> _List[_Any]:
    """Feed one observed event to an online observer; returns its current basis markings."""

    return _to_list(_unwrap(observer).Observe(_unwrap(event)))


def observer_diagnosis(observer: _Any) -> _Dict[str, str]:
    """Current ``{fault class: diagnosis state}`` of an online observer."""

    return _to_dict(_unwrap(observer).Diagnose(), value=str)


def basis_reachability_graph(diagnoser: _Any, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Any:
    """Basis reachability graph (BRG) for offline diagnosis of bounded nets [CGPS11].

    Use :func:`diagnose` on the result, or read ``Markings``, ``Edges`` and
    ``FaultFeasibility``.
    """

    return _unwrap(diagnoser).BuildBasisReachabilityGraph(_Int32(max_markings))


# --- S3PR deadlock prevention -----------------------------------------------------------
def s3pr_net(net: _Any, idle_places: _Iterable[_Any], operation_places: _Iterable[_Any],
             resource_places: _Iterable[_Any], m0: _Any) -> _Any:
    """Validate and wrap an S³PR (systems of simple sequential processes with resources) [ECM95]."""

    net = _unwrap(net)
    return S3prNet(net, _places(net, idle_places), _places(net, operation_places), _places(net, resource_places),
                   marking_of(m0, net))


def strict_minimal_siphons(s3pr: _Any) -> _List[_List[_Any]]:
    """Strict minimal siphons of an S³PR (the ones that can be emptied and cause deadlock) [ECM95]."""

    return [_to_list(s) for s in _unwrap(s3pr).StrictMinimalSiphons()]


def complementary_set(s3pr: _Any, siphon: _Iterable[_Any]) -> _List[_Any]:
    """Complementary set ``[S]`` of a siphon (operation places holding resources of ``S``) [ECM95]."""

    s3pr = _unwrap(s3pr)
    return _to_list(s3pr.ComplementarySet(_places(s3pr.Net, siphon)))


def prevent_deadlocks(s3pr: _Any, verify_liveness: bool = False, max_markings: int = DEFAULT_MAX_MARKINGS) -> _Any:
    """Ezpeleta-Colom-Martinez deadlock prevention: one monitor per strict minimal siphon [ECM95].

    Each monitor enforces ``M([S]) <= M0(S) - 1`` as a GMEC by place invariants
    [YMLA96]. Returns an ``S3prPreventionResult`` (``ControlledNet``,
    ``InitialMarking``, ``MonitorPlaces``, ``ControlledSiphons``,
    ``Constraints``, and ``IsLive`` when ``verify_liveness`` is true).
    """

    return _unwrap(s3pr).PreventDeadlocks(_Boolean(bool(verify_liveness)), _Int32(max_markings))


# --- GSPN -----------------------------------------------------------------------------
def gspn(net: _Any, timed: _Any = None, immediate: _Any = None, infinite_server: _Iterable[_Any] = ()) -> _Any:
    """Generalized stochastic Petri net [AM95].

    ``timed`` maps transitions to exponential firing rates (numbers, or
    callables ``rate(marking) -> float`` for marking-dependent rates).
    ``immediate`` maps transitions to a weight or to ``(weight, priority)``.
    Transitions in ``infinite_server`` use infinite-server semantics.
    """

    net = _unwrap(net)
    result = GeneralizedStochasticPetriNet(net)
    server = {_name_of(get_transition(net, t)) for t in _as_iterable(infinite_server)}
    for t, rate in (timed.items() if isinstance(timed, Mapping) else (timed or [])):
        t = get_transition(net, t)
        inf = _Boolean(_name_of(t) in server)
        if callable(rate):
            result = result.WithTimedTransition(t, _func(Marking, _Double, rate, float), inf)
        else:
            result = result.WithTimedTransition(t, _Double(float(rate)), inf)
    for t, spec in (immediate.items() if isinstance(immediate, Mapping) else (immediate or [])):
        weight, priority = (spec if isinstance(spec, (tuple, list)) else (spec, 1))
        result = result.WithImmediateTransition(get_transition(net, t), _Double(float(weight)), _Int32(int(priority)))
    return result


def solve_gspn(model: _Any, m0: _Any, max_markings: int = DEFAULT_MAX_MARKINGS, method: _Optional[str] = None,
               tolerance: _Optional[float] = None, max_iterations: _Optional[int] = None) -> _Any:
    """Steady state of the CTMC of a GSPN (vanishing markings eliminated) [AM95], [Ste94].

    ``method`` is a ``GspnSolverMethod`` name (``"Auto"``, ``"Direct"`` or
    ``"Iterative"``). Returns a ``GspnSolution``; see
    :func:`mean_tokens`, :func:`throughput`, :func:`probability` and
    :func:`steady_state`.
    """

    model = _unwrap(model)
    options = None
    if method is not None or tolerance is not None or max_iterations is not None:
        options = GspnSolverOptions()
        if method is not None:
            options.Method = getattr(GspnSolverMethod, method)
        if tolerance is not None:
            options.Tolerance = float(tolerance)
        if max_iterations is not None:
            options.MaxIterations = int(max_iterations)
    return model.Solve(marking_of(m0, model.Net), _Int32(max_markings), options)


def gspn_methods() -> _List[str]:
    """Names of the available ``GspnSolverMethod`` values."""

    import System

    return [str(name) for name in System.Enum.GetNames(GspnSolverMethod)]


def mean_tokens(solution: _Any, place: _Any) -> float:
    """Expected number of tokens in ``place`` at steady state [AM95]."""

    place = _unwrap(place)
    if not isinstance(place, Place):
        place = Place(str(place))
    return float(_unwrap(solution).MeanTokens(place))


def throughput(solution: _Any, transition: _Any) -> float:
    """Steady-state firing rate of a timed ``transition`` [AM95]."""

    return float(_unwrap(solution).Throughput(_unwrap_transition(transition)))


def probability(solution: _Any, marking_or_predicate: _Any) -> float:
    """Steady-state probability of a tangible marking or of a predicate ``marking -> bool``."""

    solution = _unwrap(solution)
    if callable(marking_or_predicate) and not isinstance(_unwrap(marking_or_predicate), Marking):
        return float(solution.ProbabilityThat(_func(Marking, _Boolean, marking_or_predicate, bool)))
    return float(solution.Probability(marking_of(marking_or_predicate)))


def steady_state(solution: _Any) -> _List[_Tuple[_Any, float]]:
    """``[(marking, probability)]`` over the tangible markings."""

    return [(pair.Key, float(pair.Value)) for pair in _unwrap(solution).SteadyState]


def _unwrap_transition(transition: _Any) -> _Any:
    transition = _unwrap(transition)
    return transition if isinstance(transition, Transition) else Transition(str(transition))


# --- timed event graphs (core) ------------------------------------------------------------
def timed_event_graph(net: _Any, m0: _Any, holding_times: _Any, firing_times: _Any = None,
                      name: _Optional[str] = None) -> _Any:
    """Core ``TimedEventGraph``: a marked graph with place holding times [BCOQ92, 2.5].

    ``holding_times`` maps places to durations and ``firing_times`` optionally
    maps transitions to durations. Raises ``ArgumentException`` when ``net`` is
    not a marked graph; :func:`try_timed_event_graph` returns the error instead.
    For the max-plus analysis use :mod:`ultrades.maxplus`.
    """

    net = _unwrap(net)
    holding = _net_dict(Place, _Double, holding_times, key=lambda p: get_place(net, p), value=float)
    firing = _net_dict(Transition, _Double, firing_times, key=lambda t: get_transition(net, t), value=float)
    return TimedEventGraph(net, marking_of(m0, net), holding, firing, name)


def try_timed_event_graph(net: _Any, m0: _Any, holding_times: _Any, firing_times: _Any = None,
                          name: _Optional[str] = None) -> _Tuple[_Optional[_Any], _Optional[str]]:
    """``(graph, None)`` on success, ``(None, error message)`` otherwise."""

    net = _unwrap(net)
    holding = _net_dict(Place, _Double, holding_times, key=lambda p: get_place(net, p), value=float)
    firing = _net_dict(Transition, _Double, firing_times or {}, key=lambda t: get_transition(net, t), value=float)
    ok, graph, error = TimedEventGraph.TryCreate(net, marking_of(m0, net), holding, firing, None, None, name)
    return (graph, None) if ok else (None, str(error))


def teg_from_arcs(arcs: _Iterable[_Sequence[_Any]], firing_times: _Any = None, name: _Optional[str] = None) -> _Any:
    """Timed event graph from ``(from, to, holding_time, tokens)`` arcs between transitions."""

    cache: _Dict[str, _Any] = {}

    def _t(value):
        value = _unwrap(value)
        if isinstance(value, Transition):
            return value
        return cache.setdefault(str(value), Transition(str(value)))

    entry = ValueTuple[Transition, Transition, _Double, UInt32]
    items = _net_list(entry, arcs, lambda a: entry(_t(a[0]), _t(a[1]), _Double(float(a[2])), _uint(a[3] if len(a) > 3 else 0, "tokens")))
    firing = _net_dict(Transition, _Double, firing_times, key=_t, value=float)
    return TimedEventGraph.FromArcs(items, firing, name)


def teg_arcs(graph: _Any) -> _List[_Tuple[str, str, str, float, int]]:
    """Arcs ``(from, to, via place, holding time, tokens)`` of a core timed event graph."""

    return [(_name_of(a.From), _name_of(a.To), _name_of(a.Via), float(a.HoldingTime), int(a.Tokens))
            for a in _unwrap(graph).Arcs]


def teg_to_petri_net(graph: _Any) -> _Tuple[_Any, _Any]:
    """``(PetriNet, Marking)`` of a timed event graph (the underlying marked graph)."""

    result = _unwrap(graph).ToPetriNet()
    return result.Item1, result.Item2


def teg_from_petri_net(net: _Any, m0: _Any, holding_times: _Any, firing_times: _Any = None,
                       name: _Optional[str] = None) -> _Any:
    """Inverse of :func:`teg_to_petri_net` (``TimedEventGraph.FromPetriNet``)."""

    net = _unwrap(net)
    holding = _net_dict(Place, _Double, holding_times, key=lambda p: get_place(net, p), value=float)
    firing = _net_dict(Transition, _Double, firing_times, key=lambda t: get_transition(net, t), value=float)
    return TimedEventGraph.FromPetriNet(net, marking_of(m0, net), holding, firing, name)


def to_maxplus_teg(graph: _Any) -> _Any:
    """Convert a core timed event graph into an ``UltraDES.MaxPlus.TimedEventGraph``.

    The max-plus model has one transition per core transition and one
    ``TegPlace`` per place (holding time plus the firing time of the upstream
    transition); use it with :mod:`ultrades.maxplus` (cycle time, implicit
    matrices, first-order system) [BCOQ92, 2.5].
    """

    from ultrades import maxplus

    graph = _unwrap(graph)
    places = []
    for arc in graph.Arcs:
        delay = float(arc.HoldingTime) + float(graph.FiringTime(arc.From))
        places.append(maxplus.teg_place(_name_of(arc.Via), _name_of(arc.From), _name_of(arc.To), delay, int(arc.Tokens)))
    transitions = [_name_of(t) for t in graph.Transitions]
    return maxplus.timed_event_graph(transitions, places)
