"""Import Eclipse ESCET CIF models and synthesize supervisors for them.

New in UltraDES 3.0.0. :func:`read_cif` and :func:`parse_cif` parse the
finite-domain discrete-event subset of CIF (version 0.9) [CIF14], [ESCET23]:
``import``, groups and group definitions, ``plant``/``requirement``/
``supervisor`` automata and automaton definitions, controllable and
uncontrollable events, ``const``/``alg``/``type``/``enum`` declarations,
bounded ``bool``/``int[lo..hi]``/``enum`` discrete variables, locations with
``initial``, ``marked`` and guarded edges with updates, ``alphabet`` and
``monitor`` declarations, and state or state-event exclusion invariants
(``needs`` and ``disables``). Constructs outside that subset (continuous
variables, ``input``, functions, unbounded integers, reals, strings...) raise
:class:`CifUnsupportedException`.

:func:`synthesize` runs data-based symbolic synthesis with ESCET v0.9
semantics, using the BDD engine of :mod:`ultrades.symbolic` (Algorithms 1 and
6 of [THR24]). :func:`to_plant_and_specification` builds explicit automata for
small models, to compare against the explicit algorithms of
:mod:`ultrades.automata`.

Valuations are integer lists indexed by ``CifVariable.Index`` (see
:func:`variables`): location and enum variables use 0-based codes, booleans
0/1. :func:`valuation` builds one from a name-to-value mapping.

References:
    [CIF14] D. A. van Beek, W. J. Fokkink, D. Hendriks and A. Hofkamp, "CIF 3:
    Model-Based Engineering of Supervisory Controllers", TACAS 2014, LNCS 8413.
    doi:10.1007/978-3-642-54862-8_48
    [ESCET23] W. J. Fokkink, Y. Goorden, D. Hendriks, D. A. van Beek et al.,
    "Eclipse ESCET: The Eclipse Supervisory Control Engineering Toolkit",
    TACAS 2023. doi:10.1007/978-3-031-30820-8_6
    [THR24] S. B. Thuijsman, D. Hendriks and M. A. Reniers, "Reducing the
    computational effort of symbolic supervisor synthesis", DEDS 34, 2024.
    doi:10.1007/s10626-024-00403-4
    Eclipse ESCET documentation, "CIF language reference" and "CIF data-based
    synthesis tool", https://eclipse.dev/escet/cif/
"""
import os

from System import Func, String
from System.Collections.Generic import List

from UltraDES.Cif import (
    CifEvaluationException,
    CifExplicit,
    CifImporter,
    CifParseException,
    CifSynthesis,
    CifUnsupportedException,
)

from ultrades._common import big_integer
from ultrades.symbolic import _options, statistics, to_automaton

__all__ = [
    "CifEvaluationException",
    "CifParseException",
    "CifUnsupportedException",
    "automata",
    "controlled_state_count",
    "enabled_events",
    "events",
    "is_allowed",
    "is_reachable",
    "model_summary",
    "parse_cif",
    "read_cif",
    "reachable_state_count",
    "statistics",
    "successors",
    "synthesize",
    "to_automaton",
    "to_event",
    "to_plant_and_specification",
    "valuation",
    "variables",
]


def read_cif(path):
    """Parse a ``.cif`` file (imports are resolved relative to it).

    Raises:
        CifParseException: syntax or name-resolution errors, with position.
        CifUnsupportedException: constructs outside the supported subset.
    """
    return CifImporter.FromFile(os.fspath(path))


def parse_cif(text, file_name="<string>", import_resolver=None):
    """Parse CIF source text.

    Args:
        text: CIF specification.
        file_name: Name used in error messages and to resolve relative imports.
        import_resolver: Optional callable ``path -> source text`` used for
            ``import`` directives instead of reading files.
    """
    resolver = None
    if import_resolver is not None:
        resolver = Func[String, String](lambda path: str(import_resolver(str(path))))
    return CifImporter.FromString(str(text), str(file_name), resolver)


def synthesize(model, options=None, **settings):
    """Run data-based symbolic supervisor synthesis on a CIF model.

    Computes the maximally permissive, controllable and nonblocking supervisor
    under ESCET v0.9 data-based synthesis semantics, with the BDD engine of
    [THR24]. ``options``/``settings`` are the same as for
    :func:`ultrades.symbolic.synthesis_options`.

    Returns:
        ``UltraDES.Cif.CifSymbolicSupervisor``.
    """
    return CifSynthesis.Synthesize(model, _options(options, settings))


def to_plant_and_specification(model, max_states=1_000_000):
    """Build explicit ``(plant, specification)`` automata for a small model.

    Enumerates the reachable global state space over full variable valuations
    and returns explicit plant and specification automata. Feed them to
    :func:`ultrades.automata.monolithic_supervisor` to cross-check
    :func:`synthesize`.
    """
    pair = CifExplicit.ToPlantAndSpecification(model, int(max_states))
    return pair.Item1, pair.Item2


def to_event(cif_event):
    """UltraDES event (shared instance) for a ``CifEvent``."""
    return CifExplicit.ToEvent(cif_event)


def automata(model):
    """``CifAutomaton`` objects of the model (plants, requirements, supervisors)."""
    return list(model.Automata)


def events(model):
    """``CifEvent`` objects of the model."""
    return list(model.Events)


def variables(model):
    """``CifVariable`` objects in valuation order (location variables included)."""
    return list(model.Variables)


def model_summary(model):
    """Dictionary describing the model: automata (name, kind, locations), events and sizes."""
    return {
        "automata": [
            {"name": str(a.Name), "kind": str(a.Kind), "locations": [str(x) for x in a.Locations]}
            for a in model.Automata
        ],
        "events": [{"name": str(e.Name), "controllable": bool(e.IsControllable)} for e in model.Events],
        "variables": [str(v.Name) for v in model.Variables],
        "plant_state_space_size": big_integer(model.PlantStateSpaceSize),
        "state_space_size": big_integer(model.StateSpaceSize),
    }


def valuation(model, values=None, **named):
    """Build a valuation list from ``{variable name: value}``.

    Unspecified variables are 0. Values may be ints, bools, or (for location
    variables, named like their automaton) a location name.
    """
    mapping = dict(values or {})
    mapping.update(named)
    by_name = {str(v.Name): v for v in model.Variables}
    result = [0] * len(by_name)
    for name, value in mapping.items():
        if name not in by_name:
            raise KeyError(f"unknown CIF variable {name!r}")
        variable = by_name[name]
        if isinstance(value, str):
            automaton = model.FindAutomaton(name)
            if automaton is None:
                raise ValueError(f"{name!r} is not a location variable; give an integer value")
            value = [str(x) for x in automaton.Locations].index(value)
        result[int(variable.Index)] = int(value)
    return result


def _int_list(values):
    items = List[int]()
    for value in values:
        items.Add(int(value))
    return items


def _event(supervisor, event):
    if isinstance(event, str):
        found = supervisor.Model.FindEvent(event)
        if found is None:
            raise ValueError(f"unknown CIF event {event!r}")
        return found
    return event


def is_allowed(supervisor, values):
    """``True`` if the valuation is in the controlled behavior."""
    return bool(supervisor.IsAllowed(_int_list(values)))


def is_reachable(supervisor, values):
    """``True`` if the valuation is reachable under supervision."""
    return bool(supervisor.IsReachable(_int_list(values)))


def enabled_events(supervisor, values):
    """Names of the events the supervisor enables in the valuation."""
    return [str(e.Name) for e in supervisor.EnabledEvents(_int_list(values))]


def successors(supervisor, values, event):
    """Successor valuations (lists of ints) after ``event`` (object or name)."""
    return [list(map(int, v)) for v in supervisor.Successors(_int_list(values), _event(supervisor, event))]


def reachable_state_count(supervisor):
    """Number of reachable controlled states as a Python ``int``."""
    return big_integer(supervisor.ReachableStates)


def controlled_state_count(supervisor):
    """Number of states in the controlled behavior (reachable or not) as ``int``."""
    return big_integer(supervisor.ControlledBehaviorStates)
