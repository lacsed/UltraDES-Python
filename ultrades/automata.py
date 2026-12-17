import clr
from ultrades import add_ultrades_reference
add_ultrades_reference()
clr.AddReference("System.Linq")
clr.AddReference('System.Collections')

from System import Array, ValueTuple
from System.Collections.Generic import HashSet, List

from UltraDES import (
    AbstractEvent,
    AbstractState,
    Controllability,
    DeterministicFiniteAutomaton,
    Event,
    Marking,
    ObserverAlgorithms,
    State,
    Transition,
)
from UltraDES.Diagnosability import DiagnosticsAlgoritms
from UltraDES.Opacity import OpacityAlgorithms

from IPython.display import HTML, Javascript, display
from IPython.core.getipython import get_ipython
import time
import hashlib
import os
from collections.abc import Iterable


# === Python/.NET interop helpers ===
def _as_event(event_like, event_source):
    """Return the C# ``Event`` instance for ``event_like``."""

    if isinstance(event_like, PythonEvent):
        return event_like._to_csharp()

    if isinstance(event_like, AbstractEvent):
        return event_like

    if isinstance(event_like, str):
        if not event_source:
            raise TypeError(
                "Event names can only be resolved when an automaton is provided."
            )
        for candidate in event_source:
            name = _object_name(candidate)
            if name == event_like or str(candidate) == event_like:
                return candidate
        raise ValueError(f"Unknown event '{event_like}'")

    raise TypeError(
        "Events must be UltraDES events or event names (strings) when using the Python wrapper."
    )


def _as_state(state_like, state_source):
    """Return the C# ``State`` instance for ``state_like``."""

    if isinstance(state_like, PythonState):
        return state_like._to_csharp()

    if isinstance(state_like, AbstractState):
        return state_like

    if isinstance(state_like, str):
        if not state_source:
            raise TypeError(
                "State names can only be resolved when an automaton is provided."
            )
        for candidate in state_source:
            name = _object_name(candidate)
            if name == state_like or str(candidate) == state_like:
                return candidate
        raise ValueError(f"Unknown state '{state_like}'")

    raise TypeError(
        "States must be UltraDES states or state names (strings) when using the Python wrapper."
    )


def _normalize_source(source):
    if source is None:
        return None
    return list(source)


def _object_name(obj):
    """Return the display name used by the bundled UltraDES assembly.

    Different UltraDES.dll builds expose the textual identifier as ``Name``,
    ``Alias`` or ``S``.  The Python facade normalizes those variants so wrappers
    work with both old and newer C# packages.
    """

    for attribute in ("Name", "Alias", "S"):
        if hasattr(obj, attribute):
            value = getattr(obj, attribute)
            # Composite states (e.g. CompoundState) expose ``S`` as an array of
            # component states; their display name is ``str(obj)``.
            if isinstance(value, str):
                return value
    return str(obj)


def _is_marked_state(state_obj):
    if hasattr(state_obj, "IsMarked"):
        return bool(state_obj.IsMarked)
    return state_obj.Marking == Marking.Marked


def _is_controllable_event(event_obj):
    if hasattr(event_obj, "IsControllable"):
        return bool(event_obj.IsControllable)
    return event_obj.Controllability == Controllability.Controllable


def _as_iterable(value):
    if value is None:
        return []
    if isinstance(value, (PythonEvent, AbstractEvent, PythonState, AbstractState, str)):
        return [value]
    return value


def _to_event_hashset(events, event_source=None):
    event_source = _normalize_source(event_source)
    hashset = HashSet[AbstractEvent]()
    for event in _as_iterable(events):
        if event_source is None:
            if isinstance(event, PythonEvent):
                hashset.Add(event._to_csharp())
            elif isinstance(event, AbstractEvent):
                hashset.Add(event)
            else:
                raise TypeError(
                    "Events must be UltraDES events when no automaton context is provided."
                )
        else:
            hashset.Add(_as_event(event, event_source))
    return hashset


def _to_event_array(events, event_source=None):
    event_source = _normalize_source(event_source)
    resolved_events = []
    for evt in _as_iterable(events):
        if isinstance(evt, PythonEvent):
            resolved_events.append(evt._to_csharp())
        elif event_source is None:
            resolved_events.append(_convert_event_to_csharp(evt))
        else:
            resolved_events.append(_as_event(evt, event_source))
    return Array[AbstractEvent](resolved_events)


def _to_state_list(states, state_source=None):
    state_source = _normalize_source(state_source)
    state_list = List[State]()
    for state in _as_iterable(states):
        if state_source is None:
            if isinstance(state, PythonState):
                state_list.Add(state._to_csharp())
            elif isinstance(state, State):
                state_list.Add(state)
            else:
                raise TypeError(
                    "States must be UltraDES states when no automaton context is provided."
                )
        else:
            state_list.Add(_as_state(state, state_source))
    return state_list


def _to_state_tuple_list(pairs, state_source=None):
    state_source = _normalize_source(state_source)
    tuple_type = ValueTuple[State, State]
    tuple_list = List[ValueTuple[State, State]]()
    for origin, destination in pairs:
        if state_source is None:
            if isinstance(origin, (PythonState, State)) and isinstance(
                destination, (PythonState, State)
            ):
                resolved_origin = _convert_state_to_csharp(origin)
                resolved_destination = _convert_state_to_csharp(destination)
            else:
                raise TypeError(
                    "State pairs must contain UltraDES states when no automaton context is provided."
                )
        else:
            resolved_origin = _as_state(origin, state_source)
            resolved_destination = _as_state(destination, state_source)
        tuple_list.Add(tuple_type(resolved_origin, resolved_destination))
    return tuple_list


def _resolve_abstract_state(item, state_source):
    if isinstance(item, PythonState):
        return item._to_csharp()
    if isinstance(item, AbstractState):
        return item
    if state_source is None:
        raise TypeError("States must be UltraDES states when no automaton context is provided.")
    return _as_state(item, state_source)


def _to_abstract_state_hashset(states, state_source=None):
    """Return a ``HashSet<AbstractState>`` (the type used by the 3.0.0 C# API)."""

    state_source = _normalize_source(state_source)
    hashset = HashSet[AbstractState]()
    for item in _as_iterable(states):
        hashset.Add(_resolve_abstract_state(item, state_source))
    return hashset


def _to_state_pair_hashset(pairs, state_source=None):
    """Return a ``HashSet<(AbstractState, AbstractState)>`` of secret state pairs."""

    state_source = _normalize_source(state_source)
    tuple_type = ValueTuple[AbstractState, AbstractState]
    hashset = HashSet[ValueTuple[AbstractState, AbstractState]]()
    for origin, destination in pairs:
        hashset.Add(
            tuple_type(
                _resolve_abstract_state(origin, state_source),
                _resolve_abstract_state(destination, state_source),
            )
        )
    return hashset


def _to_automaton_list(value, argument):
    """Return a ``List<DeterministicFiniteAutomaton>`` from one automaton or an iterable."""

    result = List[DeterministicFiniteAutomaton]()
    for automaton in _automata(value, argument):
        result.Add(automaton)
    return result


def load_viz_js():
    script = """
        var script = document.createElement('script');
        script.src = "https://github.com/mdaines/viz.js/releases/download/v1.8.1-pre.5/viz.js";
        document.head.appendChild(script);
    """
    display(Javascript(script))


# === Python facade types with transparent C# conversion ===
class PythonEvent:
    """Python facade for an UltraDES C# ``Event``.

    The facade keeps the original C# object internally, exposes Python-friendly
    attributes and renders the event by name when printed.
    """

    def __init__(self, name, controllable=True):
        if isinstance(name, PythonEvent):
            self._csharp_event = name._to_csharp()
        elif isinstance(name, AbstractEvent):
            self._csharp_event = name
        else:
            self._csharp_event = Event(
                str(name),
                Controllability.Controllable
                if controllable
                else Controllability.Uncontrollable,
            )

    @property
    def name(self):
        return _object_name(self._csharp_event)

    @property
    def controllable(self):
        return _is_controllable_event(self._csharp_event)

    def _to_csharp(self):
        return self._csharp_event

    def __getattr__(self, name):
        return getattr(self._csharp_event, name)

    def __repr__(self):
        ctrl = "controllable" if self.controllable else "uncontrollable"
        return f"Event('{self.name}', {ctrl})"

    def __str__(self):
        return self.name

    def __eq__(self, other):
        return self._to_csharp().Equals(_convert_event_to_csharp(other))

    def __hash__(self):
        return self._to_csharp().GetHashCode()


class PythonState:
    """Python facade for an UltraDES C# ``State``."""

    def __init__(self, name, marked=False):
        if isinstance(name, PythonState):
            self._csharp_state = name._to_csharp()
        elif isinstance(name, AbstractState):
            self._csharp_state = name
        else:
            self._csharp_state = State(
                str(name), Marking.Marked if marked else Marking.Unmarked
            )

    @property
    def name(self):
        return _object_name(self._csharp_state)

    @property
    def marked(self):
        return _is_marked_state(self._csharp_state)

    def _to_csharp(self):
        return self._csharp_state

    def __getattr__(self, name):
        return getattr(self._csharp_state, name)

    def __repr__(self):
        mark = "marked" if self.marked else "unmarked"
        return f"State('{self.name}', {mark})"

    def __str__(self):
        return self.name

    def __eq__(self, other):
        return self._to_csharp().Equals(_convert_state_to_csharp(other))

    def __hash__(self):
        return self._to_csharp().GetHashCode()


class PythonTransition:
    """Python facade for an UltraDES C# ``Transition``."""

    def __init__(self, origin, trigger=None, destination=None):
        if trigger is None and destination is None:
            if isinstance(origin, PythonTransition):
                self._csharp_transition = origin._to_csharp()
            elif isinstance(origin, Transition):
                self._csharp_transition = origin
            else:
                raise TypeError(
                    "A transition facade needs either a Transition or "
                    "(origin, trigger, destination)."
                )
        else:
            self._csharp_transition = Transition(
                _convert_state_to_csharp(origin),
                _convert_event_to_csharp(trigger),
                _convert_state_to_csharp(destination),
            )

    @property
    def origin(self):
        return PythonState(self._csharp_transition.Origin)

    @property
    def trigger(self):
        return PythonEvent(self._csharp_transition.Trigger)

    @property
    def destination(self):
        return PythonState(self._csharp_transition.Destination)

    def _to_csharp(self):
        return self._csharp_transition

    def __getattr__(self, name):
        return getattr(self._csharp_transition, name)

    def __repr__(self):
        return f"Transition({self.origin} --{self.trigger}--> {self.destination})"

    def __str__(self):
        return f"{self.origin} --{self.trigger}--> {self.destination}"

    def __iter__(self):
        return iter((self.origin, self.trigger, self.destination))

    def __len__(self):
        return 3

    def __getitem__(self, index):
        return (self.origin, self.trigger, self.destination)[index]

    def __eq__(self, other):
        return self._to_csharp().Equals(_convert_transition_to_csharp(other))

    def __hash__(self):
        return self._to_csharp().GetHashCode()


def _convert_event_to_csharp(event_obj):
    """Convert a Python/C# event facade to the underlying C# Event."""
    if isinstance(event_obj, PythonEvent):
        return event_obj._to_csharp()
    return event_obj


def _convert_state_to_csharp(state_obj):
    """Convert a Python/C# state facade to the underlying C# State."""
    if isinstance(state_obj, PythonState):
        return state_obj._to_csharp()
    return state_obj


def _convert_transition_to_csharp(transition_obj):
    """Convert a Python/C# transition facade to the underlying C# Transition."""
    if isinstance(transition_obj, PythonTransition):
        return transition_obj._to_csharp()
    return transition_obj


def _wrap_event(event_obj):
    return event_obj if isinstance(event_obj, PythonEvent) else PythonEvent(event_obj)


def _wrap_state(state_obj):
    return state_obj if isinstance(state_obj, PythonState) else PythonState(state_obj)


def _wrap_transition(transition_obj):
    return (
        transition_obj
        if isinstance(transition_obj, PythonTransition)
        else PythonTransition(transition_obj)
    )


def state(name, marked=False):
    """Create or wrap a Python state facade."""
    return PythonState(name, marked)


def is_marked(q):
    """Check if a Python or C# state is marked."""
    return _is_marked_state(_convert_state_to_csharp(q))


def event(name, controllable=True):
    """Create or wrap a Python event facade."""
    return PythonEvent(name, controllable)


def is_controllable(e):
    """Check if a Python or C# event is controllable."""
    return _is_controllable_event(_convert_event_to_csharp(e))

# Automaton
def dfa(transitions, initial, name):
    """Create a Deterministic Finite Automaton.
    
    Args:
        transitions: Iterable of transitions. Can contain:
                     - PythonTransition objects
                     - Tuples or lists (origin, event, destination)
                     - C# Transition objects
        initial: Initial state (PythonState or C# State)
        name: Automaton name (string)
    
    Returns:
        DeterministicFiniteAutomaton: The created automaton
    """
    initial_csharp = _convert_state_to_csharp(initial)
    if not isinstance(initial_csharp, AbstractState):
        raise TypeError("initial must be an UltraDES state")
    trans = List[Transition]()
    for index, item in enumerate(transitions):
        if isinstance(item, (PythonTransition, Transition)):
            trans.Add(_convert_transition_to_csharp(item))
            continue
        if not isinstance(item, (tuple, list)) or len(item) != 3:
            raise TypeError(f"transitions[{index}] must be a Transition or (origin, event, destination)")
        origin, trigger, destination = item
        origin = _convert_state_to_csharp(origin)
        trigger = _convert_event_to_csharp(trigger)
        destination = _convert_state_to_csharp(destination)
        if not isinstance(origin, AbstractState) or not isinstance(destination, AbstractState):
            raise TypeError(f"transitions[{index}] endpoints must be UltraDES states")
        if not isinstance(trigger, AbstractEvent):
            raise TypeError(f"transitions[{index}] event must be an UltraDES event")
        trans.Add(Transition(origin, trigger, destination))
    return DeterministicFiniteAutomaton(trans, initial_csharp, name)


def initial_state(G):
    return _wrap_state(G.InitialState)

def events(G):
    return [_wrap_event(e) for e in G.Events]

def states(G):
    return [_wrap_state(q) for q in G.States]

def marked_states(G):
    return [_wrap_state(q) for q in G.MarkedStates]

def transitions(G):
    return [_wrap_transition(t) for t in G.Transitions]

def simplify_states_name(G):
    return G.SimplifyStatesName()

def to_regular_expression(G):
    return G.ToRegularExpression

# Operations
def parallel_composition(G1, G2=None):
    """Compute the parallel composition of automata.
    
    Can be called in two ways:
    1. parallel_composition(G1, G2) - Two automata (backward compatible)
    2. parallel_composition(iterable) - Nonempty iterable of automata
    
    Args:
        G1: First automaton or list of automata
        G2: Second automaton (optional, for backward compatibility)
    
    Returns:
        DeterministicFiniteAutomaton: The parallel composition
    """
    # Handle list input
    if G2 is None and isinstance(G1, Iterable):
        G1 = list(G1)
        if len(G1) == 0:
            raise ValueError("At least one automaton is required")
        if len(G1) == 1:
            return G1[0]
        
        # Compute parallel composition of all automata
        result = G1[0]
        for automaton in G1[1:]:
            result = DeterministicFiniteAutomaton.ParallelComposition(result, automaton)
        return result
    
    # Handle two automata input (backward compatible)
    if G2 is None:
        raise TypeError("parallel_composition requires either 2 automata or a list of automata")
    
    return DeterministicFiniteAutomaton.ParallelComposition(G1, G2)


def product(G1, G2=None):
    """Compute the product of automata.
    
    Can be called in two ways:
    1. product(G1, G2) - Two automata (backward compatible)
    2. product(iterable) - Nonempty iterable of automata
    
    Args:
        G1: First automaton or list of automata
        G2: Second automaton (optional, for backward compatibility)
    
    Returns:
        DeterministicFiniteAutomaton: The product
    """
    # Handle list input
    if G2 is None and isinstance(G1, Iterable):
        G1 = list(G1)
        if len(G1) == 0:
            raise ValueError("At least one automaton is required")
        if len(G1) == 1:
            return G1[0]
        
        # Compute product of all automata
        result = G1[0]
        for automaton in G1[1:]:
            result = DeterministicFiniteAutomaton.Product(result, automaton)
        return result
    
    # Handle two automata input (backward compatible)
    if G2 is None:
        raise TypeError("product requires either 2 automata or a list of automata")
    
    return DeterministicFiniteAutomaton.Product(G1, G2)

def projection(G, remove):
    """Compute the projection of an automaton.
    
    Args:
        G: Automaton to project
        remove: Event, event name in G, or an iterable of either.
                These events are removed from the alphabet.
    
    Returns:
        DeterministicFiniteAutomaton: The projected automaton
    """
    return G.Projection(_to_event_hashset(remove, G.Events))


def inverse_projection(G, events):
    """Extend G's alphabet; accept events, names in G, or an iterable of them.

    New events must be supplied as event objects because their controllability
    cannot be inferred from a name.
    """
    return G.InverseProjection(_to_event_hashset(events, G.Events))


def accessible(G):
    return G.AccessiblePart

def coaccessible(G):
    return G.CoaccessiblePart

def trim(G):
    return G.Trim

def minimize(G):
    return G.Minimal

def prefix_closure(G):
    return G.PrefixClosure     

def isomorphism(G1, G2):
    return DeterministicFiniteAutomaton.Isomorphism(G1, G2)

def _automata(value, argument):
    """Normalize a single automaton or an iterable without changing its order."""
    items = [value] if isinstance(value, DeterministicFiniteAutomaton) else list(value)
    if any(not isinstance(item, DeterministicFiniteAutomaton) for item in items):
        raise TypeError(f"{argument} must contain UltraDES automata")
    return items


# Supervisory Controle
def monolithic_supervisor(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)

    return DeterministicFiniteAutomaton.MonolithicSupervisor(plants_lst, specs_lst, True)

def local_modular_supervisors(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)

    return list(DeterministicFiniteAutomaton.LocalModularSupervisor(plants_lst, specs_lst, None))

def local_modular_reduced_supervisors(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)
     
    return list(DeterministicFiniteAutomaton.LocalModularReducedSupervisor(plants_lst, specs_lst))   
    
def local_modular_localized_supervisors(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)
     
    return list(DeterministicFiniteAutomaton.LocalModularLocalizedSupervisor(plants_lst, specs_lst))     

def localized_supervisors(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)
     
    return list(DeterministicFiniteAutomaton.MonolithicLocalizedSupervisor(plants_lst, specs_lst))

def monolithic_reduced_supervisor(plants, specifications):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specifications, "specifications"):
        specs_lst.Add(e)

    return DeterministicFiniteAutomaton.MonolithicReducedSupervisor(plants_lst, specs_lst)    

# IO Operations
def read_ads(path):
    return DeterministicFiniteAutomaton.FromAdsFile(os.fspath(path))

def write_ads(G, path):
    G.ToAdsFile(os.fspath(path))

def read_fsm(path):
    return DeterministicFiniteAutomaton.FromFsmFile(os.fspath(path))

def write_fsm(G, path):
    G.ToFsmFile(os.fspath(path))

def read_wmod(path):
    plants, specs = DeterministicFiniteAutomaton.FromWmodFile(os.fspath(path), List[DeterministicFiniteAutomaton](), List[DeterministicFiniteAutomaton]())
    return (list(plants), list(specs))

def write_wmod(plants, specs, path):
    plants_lst = List[DeterministicFiniteAutomaton]()
    for p in _automata(plants, "plants"):
        plants_lst.Add(p)

    specs_lst = List[DeterministicFiniteAutomaton]()
    for e in _automata(specs, "specs"):
        specs_lst.Add(e)

    DeterministicFiniteAutomaton.ToWmodFile(os.fspath(path), plants_lst, specs_lst)

def read_xml(path, names = True):
    return DeterministicFiniteAutomaton.FromXMLFile(os.fspath(path), names)

def write_xml(G, path):
    G.ToXMLFile(os.fspath(path))

def read_bin(path):
    """Read an automaton from an UltraDES binary file.

    Since UltraDES 3.0.0 the format is detected automatically: files written by
    :func:`write_bin` (ULDS v1) and files written by UltraDES 2.x with
    ``BinaryFormatter`` are both accepted. Legacy files are decoded with a safe
    ``System.Formats.Nrbf`` reader (no type is instantiated from the file); the
    assembly is downloaded together with UltraDES on first use.
    """
    return DeterministicFiniteAutomaton.DeserializeAutomaton(os.fspath(path))

def write_bin(G, path):
    """Write ``G`` to ``path`` in the compact ULDS v1 binary format.

    Since UltraDES 3.0.0 this no longer uses ``BinaryFormatter``. ULDS files
    cannot be read by UltraDES 2.x; use :func:`write_bin_legacy` when an older
    tool must read the file.
    """
    G.SerializeAutomaton(os.fspath(path))


def read_bin_legacy(path):
    """Read an automaton written by UltraDES 2.x (``BinaryFormatter`` format).

    Prefer :func:`read_bin`, which detects legacy files automatically through a
    safe reader. This function calls the deprecated
    ``DeterministicFiniteAutomaton.DeserializeAutomatonLegacy`` method. Since
    UltraDES 3.1.1 it uses ``BinaryFormatter`` only where it is available and a
    safe ``System.Formats.Nrbf`` reader otherwise, so it also works on .NET 9 or
    later and on .NET 8 without ``allow_unsafe_binary_formatter(True)``. With
    UltraDES 3.0.x and 3.1.0 it uses ``BinaryFormatter`` itself: it is
    unavailable on .NET 9 or later and, on .NET 8, requires
    ``allow_unsafe_binary_formatter(True)``.
    """
    return DeterministicFiniteAutomaton.DeserializeAutomatonLegacy(os.fspath(path))


def write_bin_legacy(G, path):
    """Write ``G`` in the UltraDES 2.x ``BinaryFormatter`` format.

    Intended only for exchanging files with tools still on UltraDES 2.x. It
    calls the deprecated ``SerializeAutomatonLegacy`` method. Since UltraDES
    3.1.1 it uses ``BinaryFormatter`` only where it is available and an
    internal MS-NRBF writer otherwise, so it also works on .NET 9 or later and
    on .NET 8 without ``allow_unsafe_binary_formatter(True)``, and a legacy file
    that was loaded can be resaved and read again. With UltraDES 3.0.x and 3.1.0
    it needs ``BinaryFormatter``: it raises on .NET 9 or later and, on .NET 8,
    requires ``allow_unsafe_binary_formatter(True)`` first.
    """
    G.SerializeAutomatonLegacy(os.fspath(path))


def allow_unsafe_binary_formatter(enabled=True):
    """Toggle the .NET 8 ``EnableUnsafeBinaryFormatterSerialization`` switch.

    ``BinaryFormatter`` is insecure for untrusted input and is disabled by
    default on modern .NET. This sets the process-wide ``AppContext`` switch
    that .NET 8 honors so :func:`read_bin_legacy`/:func:`write_bin_legacy` can
    run. It has no effect on .NET 9 or later, where ``BinaryFormatter`` was
    removed. Not needed for :func:`read_bin`, which reads legacy files safely.
    """
    from System import AppContext

    AppContext.SetSwitch(
        "System.Runtime.Serialization.EnableUnsafeBinaryFormatterSerialization",
        bool(enabled),
    )

def write_fm(G, path):
    G.ToFM(os.fspath(path))

def show_automaton(G):
    """Display ``G`` as a diagram in the running notebook.

    Inside IPython (Colab, JupyterLab, classic Notebook, VS Code) the automaton
    is drawn as static SVG by :func:`ultrades.notebook.render` (Graphviz when
    available, otherwise a built-in Python layout), so it renders everywhere
    and is saved with the notebook; models above the size guard show a summary.
    Writing ``G`` as the last expression of a cell has the same effect.

    Outside IPython the previous behaviour is kept: an
    :class:`IPython.display.Javascript` object that loads viz.js is returned.
    """
    ipython = get_ipython()
    if ipython is None:
        return _legacy_show_automaton_js(G)
    from ultrades.notebook.display import render

    display(render(G))


def _legacy_show_automaton_js(G):
    """Legacy behaviour of :func:`show_automaton` outside IPython (viz.js from a URL)."""
    timestamp = str(time.time())
    hash_obj = hashlib.md5(timestamp.encode())
    div_id = "out_" + hash_obj.hexdigest()

    display(HTML(f'<div id="{div_id}"></div>'))

    code = f'''
    let targetDiv = document.querySelector("#{div_id}");
    const renderAutomaton = () => {{
        targetDiv.innerHTML = Viz(`{G.ToDotCode.replace("rankdir=TB", "rankdir=LR")}`, 'svg');
    }};
    if (typeof Viz === "undefined") {{
        const script = document.createElement("script");
        script.src = "https://github.com/mdaines/viz.js/releases/download/v1.8.1-pre.5/viz.js";
        script.onload = renderAutomaton;
        document.head.appendChild(script);
    }} else {{
        renderAutomaton();
    }}'''

    return Javascript(code)

# Observer Algorithms
def observer_property_verify(G, events):
    """Verify observer property on automaton.
    
    Args:
        G: Automaton to verify
        events: List of events to check (PythonEvent or Event objects)
    
    Returns:
        Tuple: (return_on_dead, determinized_observer)
    """
    events_array = _to_event_array(events, G.Events)
    list_opv = ObserverAlgorithms.ObserverPropertyVerify(G, events_array)
    return_on_dead = bool(list_opv[0])
    determinized_G = list_opv[1].Determinize

    return (return_on_dead, determinized_G)


def observer_property_search(G, events):
    """Search for observer property on automaton.
    
    Args:
        G: Automaton to search
        events: List of events to check (PythonEvent or Event objects)
    
    Returns:
        DeterministicFiniteAutomaton: The determinized observer
    """
    events_array = _to_event_array(events, G.Events)
    return ObserverAlgorithms.ObserverPropertySearch(G, events_array).Determinize


# Diagnostics
def create_observer(G, unobservable_events):
    """Construct the observer automaton for ``G``.

    ``unobservable_events`` may contain :class:`PythonEvent`, :class:`Event` instances 
    or event names (strings).
    
    Args:
        G: Automaton to create observer for
        unobservable_events: List of unobservable events
    
    Returns:
        DeterministicFiniteAutomaton: The observer automaton
    """
    # Convert PythonEvent and event names to C# Event
    events_hashset = HashSet[AbstractEvent]()
    for evt in _as_iterable(unobservable_events):
        if isinstance(evt, PythonEvent):
            events_hashset.Add(evt._to_csharp())
        else:
            events_hashset.Add(_as_event(evt, G.Events))
    
    return DiagnosticsAlgoritms.CreateObserver(G, events_hashset)


def is_diagnosable(observer):
    """Check whether the system represented by ``observer`` is diagnosable."""

    return bool(DiagnosticsAlgoritms.IsDiagnosable(observer))


# Opacity algorithms
def initial_state_opacity(G, unobservable_events, secret_states):
    """Evaluate initial-state opacity for ``G``.

    Both ``unobservable_events`` and ``secret_states`` accept :class:`PythonEvent`,
    :class:`PythonState`, UltraDES objects or their corresponding names (strings).
    Returns ``(is_opaque, estimator)`` mirroring the C# API.
    
    Args:
        G: Automaton to check
        unobservable_events: List of unobservable events
        secret_states: List of secret states
    
    Returns:
        Tuple: (is_opaque, estimator)

    Note:
        Since UltraDES 3.0.0 the estimator starts from the automaton's initial
        state (before, every state was a possible initial state). Use
        :mod:`ultrades.opacity` to pass another set of initial states.
    """
    # Convert unobservable events
    events_hashset = HashSet[AbstractEvent]()
    for evt in _as_iterable(unobservable_events):
        if isinstance(evt, PythonEvent):
            events_hashset.Add(evt._to_csharp())
        else:
            events_hashset.Add(_as_event(evt, G.Events))
    
    # Convert secret states
    states_list = List[State]()
    for st in _as_iterable(secret_states):
        if isinstance(st, PythonState):
            states_list.Add(st._to_csharp())
        else:
            states_list.Add(_as_state(st, G.States))

    result, estimator = OpacityAlgorithms.InitialStateOpacity(
        G, events_hashset, _to_abstract_state_hashset(states_list)
    )
    return bool(result), estimator


def current_step_opacity(G, unobservable_events, secret_states):
    """Evaluate current-step opacity for ``G``.

    Parameters follow the same conventions as :func:`initial_state_opacity`.
    
    Args:
        G: Automaton to check
        unobservable_events: List of unobservable events
        secret_states: List of secret states
    
    Returns:
        Tuple: (is_opaque, estimator)

    Note:
        Since UltraDES 3.0.0 the estimator starts from the automaton's initial
        state (before, every state was a possible initial state). Use
        :mod:`ultrades.opacity` to pass another set of initial states.
    """
    # Convert unobservable events
    events_hashset = HashSet[AbstractEvent]()
    for evt in _as_iterable(unobservable_events):
        if isinstance(evt, PythonEvent):
            events_hashset.Add(evt._to_csharp())
        else:
            events_hashset.Add(_as_event(evt, G.Events))
    
    # Convert secret states
    states_list = List[State]()
    for st in _as_iterable(secret_states):
        if isinstance(st, PythonState):
            states_list.Add(st._to_csharp())
        else:
            states_list.Add(_as_state(st, G.States))

    result, estimator = OpacityAlgorithms.CurrentStepOpacity(
        G, events_hashset, _to_abstract_state_hashset(states_list)
    )
    return bool(result), estimator


def initial_final_state_opacity(G, unobservable_events, secret_state_pairs):
    """Evaluate infinite-step opacity for ``G``.

    ``secret_state_pairs`` may contain ``(PythonState, PythonState)``, ``(State, State)`` 
    tuples or state name pairs.
    
    Args:
        G: Automaton to check
        unobservable_events: List of unobservable events
        secret_state_pairs: List of (origin, destination) state pairs
    
    Returns:
        Tuple: (is_opaque, estimator)

    Note:
        Since UltraDES 3.0.0 the estimator starts from the automaton's initial
        state (before, every state was a possible initial state). Use
        :mod:`ultrades.opacity` to pass another set of initial states.
    """
    # Convert unobservable events
    events_hashset = HashSet[AbstractEvent]()
    for evt in _as_iterable(unobservable_events):
        if isinstance(evt, PythonEvent):
            events_hashset.Add(evt._to_csharp())
        else:
            events_hashset.Add(_as_event(evt, G.Events))
    
    # Convert state pairs
    tuple_type = ValueTuple[State, State]
    tuple_list = List[ValueTuple[State, State]]()
    for origin, destination in secret_state_pairs:
        origin_csharp = origin._to_csharp() if isinstance(origin, PythonState) else _as_state(origin, G.States)
        dest_csharp = destination._to_csharp() if isinstance(destination, PythonState) else _as_state(destination, G.States)
        tuple_list.Add(tuple_type(origin_csharp, dest_csharp))

    secret_pairs = HashSet[ValueTuple[AbstractState, AbstractState]]()
    pair_type = ValueTuple[AbstractState, AbstractState]
    for item in tuple_list:
        secret_pairs.Add(pair_type(item.Item1, item.Item2))

    result, estimator = OpacityAlgorithms.InitialFinalStateOpacity(
        G, events_hashset, secret_pairs
    )
    return bool(result), estimator


def k_steps_opacity(G, unobservable_events, secret_states, k):
    """Evaluate ``k``-steps opacity for ``G``.

    Parameters follow the same conventions as :func:`initial_state_opacity`.
    
    Args:
        G: Automaton to check
        unobservable_events: List of unobservable events
        secret_states: List of secret states
        k: Number of steps
    
    Returns:
        Tuple: (is_opaque, estimator)

    Note:
        Since UltraDES 3.0.0 the estimator starts from the automaton's initial
        state (before, every state was a possible initial state). Use
        :mod:`ultrades.opacity` to pass another set of initial states.
    """
    # Convert unobservable events
    events_hashset = HashSet[AbstractEvent]()
    for evt in _as_iterable(unobservable_events):
        if isinstance(evt, PythonEvent):
            events_hashset.Add(evt._to_csharp())
        else:
            events_hashset.Add(_as_event(evt, G.Events))
    
    # Convert secret states
    states_list = List[State]()
    for st in _as_iterable(secret_states):
        if isinstance(st, PythonState):
            states_list.Add(st._to_csharp())
        else:
            states_list.Add(_as_state(st, G.States))

    result, estimator = OpacityAlgorithms.KStepsOpacity(
        G, events_hashset, _to_abstract_state_hashset(states_list), int(k)
    )
    return bool(result), estimator


# === UltraDES 3.0.0: compositional synthesis ===
def _compositional_statistics(stats):
    """Convert ``CompositionalSynthesisStatistics`` into a plain dictionary."""

    return {
        "initial_modules": int(stats.InitialModules),
        "final_modules": int(stats.FinalModules),
        "merges": int(stats.Merges),
        "conflict_checks": int(stats.ConflictChecks),
        "largest_conflict_check_states": int(stats.LargestConflictCheckStates),
        "largest_supervisor_states": int(stats.LargestSupervisorStates),
        "total_supervisor_states": int(stats.TotalSupervisorStates),
    }


def compositional_modular_supervisors(plants, specifications, return_statistics=False):
    """Synthesize nonconflicting modular supervisors compositionally.

    Starts from one local modular supervisor per specification (local modular
    control, de Queiroz and Cury [QC00]) and checks the modules for conflict
    with compositional nonblocking verification: modules are abstracted with
    conflict-preserving (observation-equivalence based) reductions before being
    composed, following Flordal and Malik [FM09] and the compositional
    synthesis framework of Mohajerani, Malik and Fabian [MMF14]. When two
    modules conflict they are merged and resynthesized, so the returned set is
    always nonconflicting while staying much smaller than the monolithic
    supervisor on typical manufacturing models.

    Args:
        plants: One automaton or an iterable of plant automata.
        specifications: One automaton or an iterable of specification automata.
        return_statistics: If true, also return a dictionary with the number
            of initial/final modules, merges, conflict checks and state counts.

    Returns:
        list[DeterministicFiniteAutomaton], or ``(supervisors, statistics)``
        when ``return_statistics`` is true.

    References:
        [QC00] M. H. de Queiroz and J. E. R. Cury, "Modular Supervisory Control
        of Large Scale Discrete Event Systems", WODES 2000.
        doi:10.1007/978-1-4615-4493-7_10
        [FM09] H. Flordal and R. Malik, "Compositional Verification in
        Supervisory Control", SIAM J. Control Optim. 48(3), 2009.
        doi:10.1137/070695526
        [MMF14] S. Mohajerani, R. Malik and M. Fabian, "A Framework for
        Compositional Synthesis of Modular Nonblocking Supervisors", IEEE TAC
        59(1), 2014. doi:10.1109/TAC.2013.2283109
    """
    plants_lst = _to_automaton_list(plants, "plants")
    specs_lst = _to_automaton_list(specifications, "specifications")
    supervisors, stats = DeterministicFiniteAutomaton.CompositionalModularSupervisor(
        plants_lst, specs_lst, None
    )
    supervisors = list(supervisors)
    if return_statistics:
        return supervisors, _compositional_statistics(stats)
    return supervisors


def is_conflicting_compositional(supervisors, return_largest_intermediate=False):
    """Check whether a set of supervisors is conflicting, compositionally.

    Instead of building the full synchronous product, components are
    abstracted with conflict-equivalence preserving reductions and composed
    step by step (Flordal and Malik [FM09]; conflict semantics after Malik,
    Streader and Reeves [MSR06]). Use it to verify the output of
    :func:`local_modular_supervisors` and similar modular approaches, where
    nonconflict is the condition for the modular solution to be optimal
    (Pena, Cury and Lafortune [PCL09]).

    Args:
        supervisors: Iterable of automata (supervisors, possibly with plants).
        return_largest_intermediate: If true, also return the number of states
            of the largest intermediate automaton built during the check.

    Returns:
        bool, or ``(is_conflicting, largest_intermediate_states)``.

    References:
        [FM09] doi:10.1137/070695526; [MSR06] R. Malik, D. Streader and
        S. Reeves, "Conflicts and Fair Testing", IJFCS 17(4), 2006.
        doi:10.1142/S012905410600411X; [PCL09] P. N. Pena, J. E. R. Cury and
        S. Lafortune, "Verification of Nonconflict of Supervisors Using
        Abstractions", IEEE TAC 54(12), 2009. doi:10.1109/TAC.2009.2031730
    """
    automata = _to_automaton_list(supervisors, "supervisors")
    conflicting, largest = DeterministicFiniteAutomaton.IsConflictingCompositional(automata, 0)
    if return_largest_intermediate:
        return bool(conflicting), int(largest)
    return bool(conflicting)



# === UltraDES 3.1.0: modern C# conveniences, runs and conversions ===
def parse_event(text):
    """Parse an event from text (``Event.Parse``, new in UltraDES 3.1.0).

    The format is ``name`` (controllable) or ``name:u`` (uncontrollable); ``name:c``
    is also accepted. It is the round-trip form produced by
    :func:`format_event` with ``"R"``.
    """
    return PythonEvent(Event.Parse(str(text)))


def try_parse_event(text):
    """Like :func:`parse_event` but returns ``None`` for invalid text (``Event.TryParse``)."""
    ok, result = Event.TryParse(str(text), None)
    return PythonEvent(result) if ok else None


def format_event(e, fmt="R"):
    """Format an event (``Event.ToString(format)``); ``"R"`` gives the parseable form."""
    csharp = _convert_event_to_csharp(e)
    return str(csharp.ToString(fmt, None))


def deconstruct_event(e):
    """``(name, controllable)`` of an event (C# ``var (alias, controllability) = e``)."""
    return _object_name(_convert_event_to_csharp(e)), is_controllable(e)


def deconstruct_state(q):
    """``(name, marked)`` of a state (C# ``var (alias, marking) = q``)."""
    return _object_name(_convert_state_to_csharp(q)), is_marked(q)


def deconstruct_automaton(G):
    """``(states, events, initial_state)`` of an automaton, as Python facades."""
    return states(G), events(G), initial_state(G)


def enabled_events(G, q):
    """Events enabled at state ``q`` (object or name) of ``G`` (``EnabledEvents``, 3.1.0)."""
    return [_wrap_event(e) for e in G.EnabledEvents(_as_state(q, list(G.States)))]


def step(G, q, e):
    """Successor of ``q`` by ``e`` in ``G``, or ``None`` when undefined (``TryStep``, 3.1.0)."""
    ok, nxt = G.TryStep(_as_state(q, list(G.States)), _as_event(e, list(G.Events)), None)
    return _wrap_state(nxt) if ok else None


def execute(G, *events_):
    """Strict run from the initial state; returns the final state (``G.Execute``, 3.1.0).

    Raises ``UltraDES.Systems.UndefinedTransitionException`` at the first
    undefined event. Events can be objects, facades or names. See
    :mod:`ultrades.pipes` for the ``|`` and ``>>`` operators.
    """
    if len(events_) == 1 and isinstance(events_[0], (list, tuple)):
        events_ = tuple(events_[0])
    return _wrap_state(G.Execute(_to_event_array(events_, G.Events)))


def try_execute(G, events_):
    """``(ok, final_state)`` of a strict run (``G.TryExecute``, 3.1.0); ``final_state`` is
    ``None`` when some event is undefined."""
    sequence = List[AbstractEvent]()
    for item in _as_iterable(events_):
        sequence.Add(_as_event(item, list(G.Events)))
    ok, last = G.TryExecute(sequence, None)
    return (True, _wrap_state(last)) if ok else (False, None)


def to_nfa(G):
    """The automaton as a ``NondeterministicFiniteAutomaton`` (3.1.0)."""
    return G.ToNondeterministicFiniteAutomaton()


def to_petri_net(G):
    """The automaton as a state-machine ``LabeledPetriNet`` (3.1.0)."""
    return G.ToPetriNet()


def to_efa(G, name=None):
    """The automaton as an ``ExtendedFiniteAutomaton`` without variables (3.1.0)."""
    return G.ToExtendedFiniteAutomaton(name)


def to_efa_system(G):
    """The automaton as a one-plant ``EfaSystem`` (3.1.0)."""
    return G.ToEfaSystem()


# Rich notebook display: writing an automaton in a cell draws it (see ultrades.notebook.display).
def _register_rich_display():
    from ultrades.notebook.display import _auto_register

    import UltraDES as _ultrades_ns

    nfa = getattr(_ultrades_ns, "NondeterministicFiniteAutomaton", None) or getattr(
        _ultrades_ns, "NonDeterministicFiniteAutomaton", None)
    _auto_register(DeterministicFiniteAutomaton, *([nfa] if isinstance(nfa, type) else []))


try:
    _register_rich_display()
except Exception:  # pragma: no cover - display must never break the import
    pass
