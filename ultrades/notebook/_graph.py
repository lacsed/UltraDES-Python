"""Backend-neutral graph model shared by the notebook renderers.

The objects that UltraDES-Python returns are the C# objects themselves
(``DeterministicFiniteAutomaton``, ``PetriNet``, ``ExtendedFiniteAutomaton``,
...), exposed through pythonnet. This module reads their public structure once
and turns it into a small, pure-Python :class:`Graph` that the SVG renderer,
the interactive graph and the simulator all share. Nothing here imports the
UltraDES assembly, so objects are recognised by their .NET type name (duck
typing) and the module can be imported before the runtime is loaded.

Drawing conventions follow Cassandras and Lafortune [CL08, Section 2.2.2]: a
state is a circle, the initial state has an entering arrow without origin, and
a marked state is drawn as a double circle. Following the usual practice in
supervisory control [WR87], [WC19], controllable events are drawn with solid
edges and uncontrollable events with dashed edges. Petri nets follow Murata
[Mur89]: places are circles holding their token count and transitions are bars.
EFAs [SAF07] are drawn like automata, with guards in brackets and updates after
a slash.

References
----------
[CL08] C. G. Cassandras and S. Lafortune, *Introduction to Discrete Event
    Systems*, 2nd ed. Springer, 2008.
[Mur89] T. Murata, "Petri nets: Properties, analysis and applications",
    *Proceedings of the IEEE* 77(4):541-580, 1989.
[SAF07] M. Sköldstam, K. Åkesson and M. Fabian, "Modeling of discrete event
    systems using finite automata with variables", *46th IEEE CDC*, 2007.
[WR87] W. M. Wonham and P. J. Ramadge, "On the supremal controllable
    sublanguage of a given language", *SIAM J. Control Optim.* 25(3), 1987.
[WC19] W. M. Wonham and K. Cai, *Supervisory Control of Discrete-Event
    Systems*. Springer, 2019.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

__all__ = ["Node", "Edge", "Graph", "graph_of", "kind_of", "size_of", "disabled_events"]


@dataclass
class Node:
    """A drawable vertex.

    ``kind`` is ``"state"`` (automaton state or EFA location), ``"place"`` or
    ``"transition"`` (Petri net). ``key`` is the original object (state,
    place, transition or location name) so callers can map back.
    """

    id: str
    label: str
    kind: str = "state"
    marked: bool = False
    initial: bool = False
    tokens: Optional[str] = None
    key: Any = None


@dataclass
class Edge:
    """A drawable arc; parallel transitions with the same controllability are merged.

    ``controllable`` is ``True``/``False`` for automaton and EFA edges and
    ``None`` for Petri net arcs. ``events`` keeps the original event objects
    in the same order as ``labels``.
    """

    source: str
    target: str
    labels: List[str] = field(default_factory=list)
    controllable: Optional[bool] = None
    events: List[Any] = field(default_factory=list)

    @property
    def label(self) -> str:
        return ", ".join(self.labels)


@dataclass
class Graph:
    """A drawable graph plus the summary numbers shown in captions."""

    name: str
    kind: str  # "automaton", "nfa", "petri", "efa"
    nodes: List[Node] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)

    def node_ids(self) -> List[str]:
        return [n.id for n in self.nodes]

    def initial_ids(self) -> List[str]:
        return [n.id for n in self.nodes if n.initial]


# ---------------------------------------------------------------------------
# Recognising UltraDES objects without importing the assembly
# ---------------------------------------------------------------------------

_KINDS = {
    "DeterministicFiniteAutomaton": "automaton",
    "NondeterministicFiniteAutomaton": "nfa",
    "NonDeterministicFiniteAutomaton": "nfa",
    "PetriNet": "petri",
    "ExtendedFiniteAutomaton": "efa",
    "EfaSystem": "efa_system",
}


def kind_of(obj: Any) -> Optional[str]:
    """Return ``"automaton"``, ``"nfa"``, ``"petri"``, ``"efa"``, ``"efa_system"`` or ``None``."""

    for cls in type(obj).__mro__:
        kind = _KINDS.get(cls.__name__)
        if kind is not None:
            return kind
    return None


def event_is_controllable(event: Any) -> bool:
    """Controllability of a C# event (``IsControllable`` or ``Controllability``)."""

    value = getattr(event, "IsControllable", None)
    if value is not None:
        return bool(value)
    return str(getattr(event, "Controllability", "Controllable")) == "Controllable"


def _is_marked(state: Any) -> bool:
    value = getattr(state, "IsMarked", None)
    if value is not None:
        return bool(value)
    return str(getattr(state, "Marking", "")) == "Marked"


def size_of(obj: Any) -> int:
    """Number of vertices that :func:`graph_of` would draw, read cheaply."""

    kind = kind_of(obj)
    if kind in ("automaton", "nfa"):
        size = getattr(obj, "Size", None)
        if size is not None:
            return int(size)
        return sum(1 for _ in obj.States)
    if kind == "petri":
        return sum(1 for _ in obj.Places) + sum(1 for _ in obj.Transitions)
    if kind == "efa":
        return len(list(obj.Locations))
    if kind == "efa_system":
        return sum(len(list(a.Locations)) for a in obj.Automata)
    raise TypeError(f"Cannot draw objects of type {type(obj).__name__}")


def _merge_edges(triples: Iterable[Tuple[str, str, str, Optional[bool], Any]]) -> List[Edge]:
    merged: Dict[Tuple[str, str, Optional[bool]], Edge] = {}
    for source, target, label, controllable, event in triples:
        key = (source, target, controllable)
        edge = merged.get(key)
        if edge is None:
            edge = merged[key] = Edge(source, target, [], controllable, [])
        if label not in edge.labels:
            edge.labels.append(label)
            edge.events.append(event)
    return list(merged.values())


def _automaton_graph(G: Any, kind: str) -> Graph:
    states = list(G.States)
    ids: Dict[Any, str] = {}
    by_name: Dict[str, str] = {}
    initial_states = []
    if kind == "nfa" and hasattr(G, "InitialStates"):
        initial_states = list(G.InitialStates)
    else:
        init = getattr(G, "InitialState", None)
        if init is not None:
            initial_states = [init]
    initial_names = {str(s) for s in initial_states}
    nodes = []
    for i, s in enumerate(states):
        node_id = f"q{i}"
        try:
            ids[s] = node_id
        except TypeError:  # pragma: no cover - unhashable proxy
            pass
        by_name.setdefault(str(s), node_id)
        nodes.append(Node(node_id, str(s), "state", _is_marked(s), str(s) in initial_names, key=s))

    def lookup(s: Any) -> str:
        try:
            return ids[s]
        except (KeyError, TypeError):
            return by_name[str(s)]

    triples = []
    count = 0
    for t in G.Transitions:
        ev = t.Trigger
        count += 1
        triples.append((lookup(t.Origin), lookup(t.Destination), str(ev), event_is_controllable(ev), ev))
    alphabet = list(G.Events)
    stats = {
        "states": len(states),
        "events": len(alphabet),
        "uncontrollable": sum(1 for e in alphabet if not event_is_controllable(e)),
        "transitions": count,
        "marked": sum(1 for n in nodes if n.marked),
    }
    return Graph(str(getattr(G, "Name", "") or ""), kind, nodes, _merge_edges(triples), stats)


def _marking_lookup(marking: Any):
    if marking is None:
        return lambda p: None
    if isinstance(marking, dict):
        table = {str(k): v for k, v in marking.items()}
        return lambda p: table.get(str(p), 0)

    def get(p):
        try:
            return marking[p]
        except Exception:
            return 0

    return get


def _petri_graph(P: Any, marking: Any = None) -> Graph:
    places = list(P.Places)
    transitions = list(P.Transitions)
    tokens_of = _marking_lookup(marking)
    nodes: List[Node] = []
    ids: Dict[Tuple[str, str], str] = {}
    for i, p in enumerate(places):
        ids[("p", str(p))] = f"p{i}"
        if marking is None:
            text = None
        else:
            count = tokens_of(p)
            if count is None:
                text = "\u03c9"
            else:
                text = str(int(count)) if int(count) > 0 else ""
        nodes.append(Node(f"p{i}", str(p), "place", tokens=text, key=p))
    for i, t in enumerate(transitions):
        ids[("t", str(t))] = f"t{i}"
        nodes.append(Node(f"t{i}", str(t), "transition", key=t))

    def node_id(x: Any) -> str:
        tag = "p" if type(x).__name__ == "Place" else "t"
        return ids.get((tag, str(x))) or ids[("t" if tag == "p" else "p", str(x))]

    edges = []
    for arc in P.Arcs:
        x, y = arc.Item1, arc.Item2
        w = int(P.Weight(x, y))
        edges.append(Edge(node_id(x), node_id(y), [str(w)] if w > 1 else [], None, []))
    stats = {"places": len(places), "transitions": len(transitions), "arcs": len(edges)}
    return Graph(str(getattr(P, "Name", "") or ""), "petri", nodes, edges, stats)


def _efa_edge_label(t: Any) -> str:
    label = str(t.Event)
    guard = getattr(t, "Guard", None)
    if guard is not None:
        text = str(guard)
        if text and text.lower() != "true":
            label += f" [{text}]"
    updates = list(getattr(t, "Updates", None) or [])
    if updates:
        label += " / " + "; ".join(str(u) for u in updates)
    return label


def _efa_graph(A: Any, prefix: str = "l") -> Graph:
    locations = list(A.Locations)
    initial = str(A.InitialLocation)
    marked = {str(x) for x in A.MarkedLocations}
    ids = {}
    nodes = []
    for i, loc in enumerate(locations):
        ids[str(loc)] = f"{prefix}{i}"
        nodes.append(Node(f"{prefix}{i}", str(loc), "state", str(loc) in marked, str(loc) == initial, key=str(loc)))
    triples = []
    count = 0
    for t in A.Transitions:
        count += 1
        triples.append((ids[str(t.Source)], ids[str(t.Target)], _efa_edge_label(t), event_is_controllable(t.Event), t.Event))
    stats = {"locations": len(locations), "events": len(list(A.Alphabet)), "transitions": count,
             "marked": len(marked)}
    return Graph(str(A.Name), "efa", nodes, _merge_edges(triples), stats)


def graph_of(obj: Any, marking: Any = None) -> Graph:
    """Read ``obj`` into a :class:`Graph`.

    ``marking`` (Petri nets only) is a ``Marking`` or a ``{place: tokens}``
    mapping whose token counts are written inside the places.
    """

    kind = kind_of(obj)
    if kind in ("automaton", "nfa"):
        return _automaton_graph(obj, kind)
    if kind == "petri":
        return _petri_graph(obj, marking)
    if kind == "efa":
        return _efa_graph(obj)
    raise TypeError(f"Cannot draw objects of type {type(obj).__name__}")


# ---------------------------------------------------------------------------
# Disablement stubs
# ---------------------------------------------------------------------------

def _dfa_tables(G: Any):
    """`(states, delta, alphabet)` of a DFA: names, `delta[q][e] = q'`, alphabet names."""

    states = [str(s) for s in G.States]
    delta: Dict[str, Dict[str, str]] = {q: {} for q in states}
    for t in G.Transitions:
        delta.setdefault(str(t.Origin), {})[str(t.Trigger)] = str(t.Destination)
    return states, delta, [str(e) for e in G.Events]


def _plant_enabled_by_state(S: Any, G: Any) -> Dict[str, Set[str]]:
    """Events enabled in the plant for each supervisor state, from the closed loop `G || S`.

    The pairs `(q, x)` reachable in `G || S` are explored from the initial
    states; for a supervisor state `x` the result is the union, over the plant
    states `q` paired with `x`, of the events enabled in `q`.
    """

    from collections import deque

    _, dg, _ = _dfa_tables(G)
    _, ds, _ = _dfa_tables(S)
    start = (str(G.InitialState), str(S.InitialState))
    seen = {start}
    queue = deque([start])
    pairs: Dict[str, Set[str]] = {}
    while queue:
        q, x = queue.popleft()
        pairs.setdefault(x, set()).add(q)
        for e, q2 in dg.get(q, {}).items():
            x2 = ds.get(x, {}).get(e)
            if x2 is not None and (q2, x2) not in seen:
                seen.add((q2, x2))
                queue.append((q2, x2))
    return {x: {e for q in qs for e in dg.get(q, {})} for x, qs in pairs.items()}


def disabled_events(obj: Any, plant: Any = None) -> Dict[str, List[str]]:
    """Events of the alphabet with no transition in each state: `{state name: [event names]}`.

    Only deterministic and nondeterministic automata are considered (an empty
    mapping is returned for other models). With `plant`, the events are
    restricted to those enabled in the plant states paired with the state in
    the closed loop `plant || obj` (the classic supervisor disablement).
    Events keep the order of the alphabet.
    """

    kind = kind_of(obj)
    if kind not in ("automaton", "nfa"):
        return {}
    alphabet = [str(e) for e in obj.Events]
    defined: Dict[str, Set[str]] = {str(s): set() for s in obj.States}
    for t in obj.Transitions:
        defined.setdefault(str(t.Origin), set()).add(str(t.Trigger))
    allowed: Optional[Dict[str, Set[str]]] = None
    if plant is not None:
        if kind_of(plant) != "automaton" or kind != "automaton":
            raise TypeError("plant= needs deterministic finite automata for both the supervisor and the plant")
        allowed = _plant_enabled_by_state(obj, plant)
    result: Dict[str, List[str]] = {}
    for q, defs in defined.items():
        missing = [e for e in alphabet if e not in defs]
        if allowed is not None:
            enabled = allowed.get(q, set())
            missing = [e for e in missing if e in enabled]
        if missing:
            result[q] = missing
    return result
