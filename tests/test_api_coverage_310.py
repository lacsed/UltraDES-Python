"""Comprehensive public-API coverage tests for UltraDES-Python 3.1.0.

Covers every public function (no leading underscore, defined in the module
itself) of:
- ``ultrades.pipes``
- ``ultrades.systems``
- ``ultrades.conversions``
- ``ultrades.petrinets`` (3.1.0 block from ``DEFAULT_MAX_MARKINGS`` to end)
- ``ultrades.automata`` (3.1.0 block from ``parse_event`` to end)

Examples follow the UltraDES 3.1.0 wiki pages:
``Pipe-operators-and-common-interfaces.md``, ``Model-conversions.md``, and
``Petri-nets.md``.
"""
from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Dict, Set

import pytest

import ultrades.automata as automata
import ultrades.conversions as conversions
import ultrades.efa as efa
import ultrades.maxplus as maxplus
import ultrades.petrinets as petrinets
import ultrades.pipes as pipes
import ultrades.systems as systems
import ultrades.timed as timed


# ---------------------------------------------------------------------------
# Inspect-based public-API discovery and coverage guard
# ---------------------------------------------------------------------------

def _line_of_assignment(module, symbol: str) -> int:
    lines, first_line = inspect.getsourcelines(module)
    prefix = f"{symbol} ="
    for offset, line in enumerate(lines):
        if line.lstrip().startswith(prefix):
            return first_line + offset
    raise AssertionError(f"Could not locate '{prefix}' in {module.__name__}")


def _discover_module_functions(module, start_line: int = 0) -> Set[str]:
    names: Set[str] = set()
    for name, fn in inspect.getmembers(module, inspect.isfunction):
        if name.startswith("_"):
            continue
        if fn.__module__ != module.__name__:
            continue
        _, lineno = inspect.getsourcelines(fn)
        if lineno >= start_line:
            names.add(name)
    return names


def _discover_target_functions() -> Dict[str, Set[str]]:
    petrinets_start = _line_of_assignment(petrinets, "DEFAULT_MAX_MARKINGS")
    automata_start = inspect.getsourcelines(automata.parse_event)[1]
    return {
        "ultrades.pipes": _discover_module_functions(pipes),
        "ultrades.systems": _discover_module_functions(systems),
        "ultrades.conversions": _discover_module_functions(conversions),
        "ultrades.petrinets": _discover_module_functions(petrinets, petrinets_start),
        "ultrades.automata": _discover_module_functions(automata, automata_start),
    }


EXERCISED_FUNCTIONS: Dict[str, Set[str]] = {
    "ultrades.pipes": {
        "execute",
        "resolve_label",
        "resolve_state",
        "run",
        "start",
        "start_at",
        "start_set",
        "try_execute",
        "try_step",
    },
    "ultrades.systems": {
        "accepts",
        "alphabet",
        "deadlocks",
        "edges",
        "enabled",
        "finite_transition_system",
        "generates",
        "implements",
        "initial_states",
        "interfaces",
        "is_deadlock_free",
        "is_discrete_event_system",
        "is_marked",
        "is_nonblocking",
        "is_reversible",
        "reachability_graph",
        "reachable",
        "state_and_label_types",
        "states",
        "strongly_connected_components",
        "successors",
        "to_automaton",
        "traces",
    },
    "ultrades.conversions": {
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
    },
    "ultrades.petrinets": {
        "add_admissible_monitors",
        "add_monitors",
        "basis_marking_diagnoser",
        "basis_reachability_graph",
        "bound",
        "build",
        "builder",
        "classify",
        "complementary_set",
        "consistent_basis_markings",
        "deadlocks",
        "diagnose",
        "diagnosis_observer",
        "empty_siphons",
        "evaluate_invariant",
        "extended_petri_net",
        "fire",
        "firing_count_vector",
        "format_marking",
        "get_place",
        "get_transition",
        "gmec",
        "gmec_is_satisfied",
        "graph_edges",
        "graph_markings",
        "gspn",
        "gspn_methods",
        "has_omega",
        "home_markings",
        "incidence",
        "incidence_matrices",
        "inhibitor_arc",
        "invariant_weights",
        "is_admissible",
        "is_asymmetric_choice",
        "is_bounded",
        "is_commoner_satisfied",
        "is_conservative",
        "is_consistent",
        "is_covered_by_place_invariants",
        "is_covered_by_transition_invariants",
        "is_deadlock_free",
        "is_enabled",
        "is_extended_free_choice",
        "is_free_choice",
        "is_k_bounded",
        "is_live",
        "is_marked_graph",
        "is_ordinary",
        "is_pure",
        "is_repetitive",
        "is_reversible",
        "is_safe",
        "is_state_machine",
        "is_structurally_bounded",
        "label",
        "labeled_petri_net",
        "liveness",
        "liveness_levels",
        "make_admissible",
        "marking_of",
        "marking_to_dict",
        "marking_with",
        "mean_tokens",
        "minimal_coverability_graph",
        "minimal_explanations",
        "minimal_siphons",
        "minimal_traps",
        "observe",
        "observer_diagnosis",
        "petri_system",
        "place_invariants",
        "place_map",
        "prevent_deadlocks",
        "probability",
        "reachability_graph",
        "reachable_markings",
        "reset_arc",
        "s3pr_net",
        "solve_gspn",
        "state_equation",
        "steady_state",
        "strict_minimal_siphons",
        "teg_arcs",
        "teg_from_arcs",
        "teg_from_petri_net",
        "teg_to_petri_net",
        "throughput",
        "timed_event_graph",
        "to_maxplus_teg",
        "token_count",
        "tokens",
        "transition_invariants",
        "transition_map",
        "transitions_labelled",
        "try_fire",
        "try_reachability_graph",
        "try_timed_event_graph",
        "with_complementary_places",
    },
    "ultrades.automata": {
        "deconstruct_automaton",
        "deconstruct_event",
        "deconstruct_state",
        "enabled_events",
        "execute",
        "format_event",
        "parse_event",
        "step",
        "to_efa",
        "to_efa_system",
        "to_nfa",
        "to_petri_net",
        "try_execute",
        "try_parse_event",
    },
}

_ALIAS_TO_MODULE = {
    "pipes": "ultrades.pipes",
    "systems": "ultrades.systems",
    "conversions": "ultrades.conversions",
    "petrinets": "ultrades.petrinets",
    "automata": "ultrades.automata",
}


def _ast_called_in_tests() -> Dict[str, Set[str]]:
    source = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=__file__)
    called: Dict[str, Set[str]] = {mod: set() for mod in _ALIAS_TO_MODULE.values()}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            for child in ast.walk(node):
                if (
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and isinstance(child.func.value, ast.Name)
                    and child.func.value.id in _ALIAS_TO_MODULE
                ):
                    mod_name = _ALIAS_TO_MODULE[child.func.value.id]
                    called[mod_name].add(child.func.attr)
    return called


def test_public_api_inventory_is_fully_exercised():
    """Every public function discovered via inspect must be exercised by a test."""
    discovered = _discover_target_functions()
    called = _ast_called_in_tests()

    assert set(discovered.keys()) == set(EXERCISED_FUNCTIONS.keys())
    for mod_name, public_fns in discovered.items():
        exercised = EXERCISED_FUNCTIONS[mod_name]
        missing = public_fns - exercised
        assert not missing, f"Untested public functions in {mod_name}: {sorted(missing)}"
        extra = exercised - public_fns
        assert not extra, f"Non-existent or non-public names in {mod_name}: {sorted(extra)}"
        uncalled = exercised - called[mod_name]
        assert not uncalled, f"Listed but never called in any test_* for {mod_name}: {sorted(uncalled)}"


# ---------------------------------------------------------------------------
# Shared fixtures based on wiki examples
# ---------------------------------------------------------------------------

def _machine_example():
    """Machine DFA from Pipe-operators-and-common-interfaces.md."""
    idle = automata.state("idle", marked=True)
    busy = automata.state("busy", marked=False)
    start_ev = automata.event("start", controllable=True)
    finish_ev = automata.event("finish", controllable=False)
    machine = automata.dfa(
        [(idle, start_ev, busy), (busy, finish_ev, idle)],
        idle,
        "M",
    )
    return machine, idle, busy, start_ev, finish_ev


def _buffer_net():
    """Single-slot buffer Petri net from Petri-nets.md / Model-conversions.md."""
    net = petrinets.build(
        "buffer",
        [("empty", "put"), ("put", "full"), ("full", "get"), ("get", "empty")],
        places=["empty", "full"],
    )
    m0 = petrinets.marking_of({"empty": 1}, net)
    return net, m0


def _plant_and_spec():
    """Plant and specification DFAs from Model-conversions.md / Program.cs."""
    i = automata.state("i", marked=True)
    w = automata.state("w", marked=False)
    a = automata.event("a", controllable=True)
    b = automata.event("b", controllable=False)
    c = automata.event("c", controllable=True)
    plant = automata.dfa([(i, a, w), (w, b, i), (i, c, i)], i, "G")

    s0 = automata.state("s0", marked=True)
    s1 = automata.state("s1", marked=True)
    spec = automata.dfa([(s0, a, s1), (s1, c, s0), (s1, b, s1)], s0, "E")
    return plant, spec, a, b, c


# ---------------------------------------------------------------------------
# ultrades.automata (3.1.0 block: 14 public functions)
# ---------------------------------------------------------------------------

def test_automata_parse_format_and_deconstruct():
    """Event parsing, round-trip formatting, and deconstruction (3.1.0)."""
    ev_c = automata.parse_event("start")
    assert ev_c.name == "start" and ev_c.controllable
    ev_c_explicit = automata.parse_event("start:c")
    assert ev_c_explicit == ev_c
    ev_u = automata.parse_event("finish:u")
    assert ev_u.name == "finish" and not ev_u.controllable

    with pytest.raises(Exception):
        automata.parse_event("")

    parsed = automata.try_parse_event("b:u")
    assert parsed is not None and parsed.name == "b" and not parsed.controllable
    assert automata.try_parse_event("plain").controllable
    assert automata.try_parse_event("") is None

    assert automata.format_event(ev_u, "R") == "finish:u"
    assert automata.parse_event(automata.format_event(ev_u, "R")) == ev_u
    assert automata.format_event(ev_c, "R") == "start:c"
    assert automata.parse_event(automata.format_event(ev_c, "R")) == ev_c
    assert automata.format_event(ev_u, "") == "finish"

    name_u, ctrl_u = automata.deconstruct_event(ev_u)
    assert (name_u, ctrl_u) == ("finish", False)
    assert automata.deconstruct_event(ev_c._to_csharp()) == ("start", True)

    idle = automata.state("idle", marked=True)
    busy = automata.state("busy", marked=False)
    assert automata.deconstruct_state(idle) == ("idle", True)
    assert automata.deconstruct_state(busy._to_csharp()) == ("busy", False)

    machine, _, _, _, _ = _machine_example()
    st_list, ev_list, init_st = automata.deconstruct_automaton(machine)
    assert {s.name for s in st_list} == {"idle", "busy"}
    assert {e.name for e in ev_list} == {"start", "finish"}
    assert init_st.name == "idle" and init_st.marked


def test_automata_step_execute_and_conversions():
    """Enabled events, single-step, strict/try execute, and model conversions."""
    machine, idle, busy, start_ev, finish_ev = _machine_example()

    assert [e.name for e in automata.enabled_events(machine, "idle")] == ["start"]
    assert [e.name for e in automata.enabled_events(machine, busy)] == ["finish"]

    assert automata.step(machine, "idle", "start") == busy
    assert automata.step(machine, busy, finish_ev) == idle
    assert automata.step(machine, "idle", "finish") is None

    assert automata.execute(machine, start_ev, finish_ev, "start") == busy
    assert automata.execute(machine, ["start", "finish"]) == idle
    with pytest.raises(pipes.UndefinedTransitionException):
        automata.execute(machine, "start", "start")

    ok, last = automata.try_execute(machine, [start_ev, finish_ev])
    assert ok is True and last == idle
    assert automata.try_execute(machine, ["start", "start"]) == (False, None)

    nfa_m = automata.to_nfa(machine)
    assert systems.accepts(nfa_m, [start_ev, finish_ev])
    assert not systems.accepts(nfa_m, [start_ev])

    pn_m = automata.to_petri_net(machine)
    assert conversions.to_dfa(pn_m).Size == machine.Size

    efa_m = automata.to_efa(machine, name="M_efa")
    assert efa_m.Name == "M_efa"
    assert efa.flatten(efa_m).Size == machine.Size

    efa_sys = automata.to_efa_system(machine)
    plant_dfa, _ = efa.flatten(efa_sys)
    assert plant_dfa.Size == machine.Size


# ---------------------------------------------------------------------------
# ultrades.pipes (9 public functions)
# ---------------------------------------------------------------------------

def test_pipes_resolve_and_deterministic_runs():
    """Wiki machine example: |, >>, then, step, try_step, deconstruction, branching."""
    machine, idle, busy, start_ev, finish_ev = _machine_example()

    assert str(pipes.resolve_label(machine, "start")) == "start"
    assert pipes.resolve_label(machine, finish_ev) == finish_ev._to_csharp()
    with pytest.raises(ValueError):
        pipes.resolve_label(machine, "nonexistent")

    assert str(pipes.resolve_state(machine, "busy")) == "busy"
    assert pipes.resolve_state(machine, idle) == idle._to_csharp()
    with pytest.raises(ValueError):
        pipes.resolve_state(machine, "ghost")

    r = pipes.start(machine) | start_ev | "finish"
    assert r.is_defined and not r.has_failed and r.is_marked
    assert r.state == idle
    assert [e.name for e in r.trace] == ["start", "finish"]
    assert [e.name for e in r.enabled] == ["start"]
    assert r.system is machine

    # Deconstruction and value equality/branching
    prefix = pipes.start(machine) | "start"
    st, defined = prefix
    assert st == busy and defined is True
    branch_ok = prefix | "finish"
    branch_fail = prefix | "start"
    assert branch_ok.is_defined and branch_ok.state == idle
    assert not branch_fail.is_defined and branch_fail.has_failed
    assert branch_fail.failed_label == start_ev
    assert [e.name for e in branch_fail.trace] == ["start"]
    assert branch_ok == (pipes.start(machine).then("start", "finish"))
    assert hash(branch_ok) == hash(pipes.start(machine).then("start", "finish"))

    # Strict stepping (>> and .step) and .try_step
    r_strict = pipes.start(machine) >> "start" >> "finish"
    assert r_strict.state == idle
    assert pipes.start(machine).step("start", "finish").state == idle
    with pytest.raises(pipes.UndefinedTransitionException):
        _ = pipes.start(machine) >> "start" >> "start"
    assert pipes.start(machine).try_step("start").state == busy
    assert pipes.start(machine).try_step("finish") is None

    # start_at, run, execute, try_execute, try_step
    from_busy = pipes.start_at(machine, "busy") | "finish"
    assert from_busy.is_defined and from_busy.state == idle
    assert pipes.start(machine, initial="busy").state == busy

    assert pipes.run(machine, "start", "finish").state == idle
    assert pipes.run(machine).state == idle
    assert pipes.execute(machine, "start", "finish", "start") == busy
    assert pipes.execute(machine, ["start", "finish"]) == idle
    with pytest.raises(pipes.UndefinedTransitionException):
        pipes.execute(machine, "finish")

    assert pipes.try_execute(machine, ["start", "finish"]) == (True, idle)
    assert pipes.try_execute(machine, ["start", "start"]) == (False, None)
    assert pipes.try_step(machine, "idle", "start") == busy
    assert pipes.try_step(machine, "idle", "finish") is None


def test_pipes_petri_nfa_and_timed_runs():
    """Pipes on PetriNet, PetriNetSystem, PetriReachabilityGraph, NFA, and TDES ticks."""
    net, m0 = _buffer_net()
    ps = petrinets.petri_system(net, m0)
    rg = petrinets.reachability_graph(net, m0)

    # Plain PetriNet requires initial marking and supports optional is_marked predicate
    with pytest.raises(TypeError):
        pipes.start(net)
    pn_run = pipes.start(net, m0, is_marked=lambda m: petrinets.tokens(m, "full") == 1) | "put"
    assert pn_run.is_defined and pn_run.is_marked
    assert petrinets.tokens(pn_run.state, "full") == 1

    # try_step on plain PetriNet and ExtendedPetriNet (explicit interface implementation)
    m1 = pipes.try_step(net, m0, "put")
    assert m1 is not None and petrinets.tokens(m1, "full") == 1
    assert pipes.try_step(net, m0, "get") is None

    ext = petrinets.extended_petri_net(net, capacities={"full": 1})
    m1_ext = pipes.try_step(ext, m0, "put")
    assert m1_ext is not None and petrinets.tokens(m1_ext, "full") == 1

    # resolve_state by string on PetriReachabilityGraph (explicit IFiniteTransitionSystem)
    rg_m0_str = str(systems.states(rg)[0])
    assert pipes.resolve_state(rg, rg_m0_str) == m0
    assert pipes.start_at(ps, m1).step("get").state == m0

    # Nondeterministic SetRun via start and start_set
    q0 = automata.state("q0", marked=False)
    q1 = automata.state("q1", marked=False)
    q2 = automata.state("q2", marked=True)
    a, b = automata.event("a"), automata.event("b")
    nfa_g = conversions.nfa([(q0, a, q1), (q0, a, q2), (q1, b, q2)], q0, "N")

    sr = pipes.start(nfa_g) | a
    assert not sr.is_empty and sr.contains_marked
    assert {s.name for s in sr.states} == {"q1", "q2"}
    assert [e.name for e in sr.trace] == ["a"]
    assert [e.name for e in sr.enabled] == ["b"]
    sr_b = sr.then("b")
    assert {s.name for s in sr_b.states} == {"q2"}
    assert (sr_b | "a").is_empty

    sr_from_dfa = pipes.start_set(_machine_example()[0]) | "start"
    assert {s.name for s in sr_from_dfa.states} == {"busy"}
    assert not sr_from_dfa.contains_marked

    # Timed tick / ticks on a DFA with DEFAULT_TICK
    s0, s1 = automata.state("s0", True), automata.state("s1", False)
    clk = automata.dfa([(s0, timed.DEFAULT_TICK, s1), (s1, timed.DEFAULT_TICK, s0)], s0, "Clk")
    assert pipes.start(clk).tick().state == s1
    r_ticks = pipes.start(clk).ticks(2)
    assert r_ticks.is_defined and r_ticks.state == s0 and len(r_ticks.trace) == 2


# ---------------------------------------------------------------------------
# ultrades.systems (23 public functions)
# ---------------------------------------------------------------------------

def test_systems_interfaces_and_algorithms_on_dfa():
    """All common-interface queries and generic algorithms on a DFA."""
    machine, idle, busy, start_ev, finish_ev = _machine_example()

    ifaces = systems.interfaces(machine)
    assert ifaces == [
        "ITransitionRelation",
        "IDeterministicTransitionRelation",
        "ILabelledTransitionSystem",
        "IDeterministicTransitionSystem",
        "IFiniteTransitionSystem",
        "IDiscreteEventSystem",
    ]
    assert systems.implements(machine, "IFiniteTransitionSystem")
    assert not systems.implements(machine, "NonExistentInterface")
    assert systems.is_discrete_event_system(machine)

    st_type, lbl_type = systems.state_and_label_types(machine)
    assert st_type.FullName == "UltraDES.AbstractState"
    assert lbl_type.FullName == "UltraDES.AbstractEvent"

    assert {e.name for e in systems.alphabet(machine)} == {"start", "finish"}
    assert [e.name for e in systems.enabled(machine, "idle")] == ["start"]
    assert systems.successors(machine, "idle", "start") == [busy]
    assert systems.successors(machine, "idle", "finish") == []
    assert systems.initial_states(machine) == [idle]
    assert systems.is_marked(machine, "idle") is True
    assert systems.is_marked(machine, "busy") is False

    assert {s.name for s in systems.states(machine)} == {"idle", "busy"}
    edge_triples = {(s.name, e.name, t.name) for s, e, t in systems.edges(machine)}
    assert edge_triples == {("idle", "start", "busy"), ("busy", "finish", "idle")}

    assert {s.name for s in systems.reachable(machine)} == {"idle", "busy"}
    assert systems.deadlocks(machine) == []
    assert systems.is_deadlock_free(machine) is True
    assert systems.is_nonblocking(machine) is True
    assert systems.is_reversible(machine) is True

    sccs = systems.strongly_connected_components(machine)
    assert len(sccs) == 1 and {s.name for s in sccs[0]} == {"idle", "busy"}

    tr = systems.traces(machine, max_length=3)
    tr_names = [[e.name for e in seq] for seq in tr]
    assert tr_names == [[], ["start"], ["start", "finish"], ["start", "finish", "start"]]

    assert systems.accepts(machine, [start_ev, finish_ev]) is True
    assert systems.accepts(machine, ["start"]) is False
    assert systems.generates(machine, ["start"]) is True
    assert systems.generates(machine, ["finish"]) is False

    rg = systems.reachability_graph(machine)
    assert len(systems.states(rg)) == 2
    assert len(systems.edges(rg)) == 2


def test_systems_across_petri_fts_and_to_automaton():
    """Generic algorithms on PetriNet, PetriNetSystem, LabeledPetriNet, and FTS."""
    net, m0 = _buffer_net()
    assert not systems.is_discrete_event_system(net)
    assert systems.interfaces(net) == ["ITransitionRelation", "IDeterministicTransitionRelation"]
    assert {str(t) for t in systems.alphabet(net)} == {"put", "get"}
    assert [str(t) for t in systems.enabled(net, m0)] == ["put"]
    succs = systems.successors(net, m0, "put")
    assert len(succs) == 1 and petrinets.tokens(succs[0], "full") == 1

    rg_pn = petrinets.reachability_graph(net, m0)
    assert len(systems.states(rg_pn)) == 2
    assert len(systems.edges(rg_pn)) == 2

    ps = petrinets.petri_system(net, m0)
    assert not systems.is_discrete_event_system(ps)
    with pytest.raises(TypeError):
        systems.to_automaton(ps)

    put_ev = automata.event("put", True)
    get_ev = automata.event("get", False)
    lpn = petrinets.labeled_petri_net(net, {"put": put_ev, "get": get_ev}, m0)
    assert systems.is_discrete_event_system(lpn)
    dfa_from_lpn = systems.to_automaton(
        lpn,
        state_namer=lambda m: f"M({petrinets.tokens(m, 'empty')},{petrinets.tokens(m, 'full')})",
    )
    assert dfa_from_lpn.Size == 2
    assert {s.name for s in automata.states(dfa_from_lpn)} == {"M(1,0)", "M(0,1)"}

    # Explicit FiniteTransitionSystem with a blocking/deadlock branch
    fts = systems.finite_transition_system(
        "Branch",
        states=["s0", "s1", "dead"],
        initial_states=["s0"],
        alphabet=["ok", "fail"],
        edges=[("s0", "ok", "s1"), ("s1", "ok", "s0"), ("s0", "fail", "dead")],
        marked_states=["s0"],
    )
    assert systems.states(fts) == ["s0", "s1", "dead"]
    assert len(systems.edges(fts)) == 3
    assert systems.deadlocks(fts) == ["dead"]
    assert not systems.is_deadlock_free(fts)
    assert not systems.is_nonblocking(fts)
    assert not systems.is_reversible(fts)
    assert systems.generates(fts, ["fail"])
    assert not systems.accepts(fts, ["fail"])
    assert systems.accepts(fts, ["ok", "ok"])
    assert len(systems.strongly_connected_components(fts)) == 2


# ---------------------------------------------------------------------------
# ultrades.conversions (18 public functions)
# ---------------------------------------------------------------------------

def test_conversions_automata_and_regex():
    """DFA <-> NFA <-> LabeledPetriNet <-> RegularExpression round-trips."""
    machine, _, _, start_ev, finish_ev = _machine_example()

    nfa_from_dfa = conversions.dfa_to_nfa(machine)
    assert len(systems.states(nfa_from_dfa)) == 2
    assert conversions.nfa_to_dfa(nfa_from_dfa).Size == 2
    assert conversions.to_dfa(nfa_from_dfa).Size == 2
    assert len(systems.states(conversions.to_nfa(machine))) == 2

    # Nondeterministic NFA built with conversions.nfa
    q0 = automata.state("q0", False)
    q1 = automata.state("q1", False)
    q2 = automata.state("q2", True)
    a, b = automata.event("a"), automata.event("b")
    nd = conversions.nfa([(q0, a, q1), (q0, a, q2), (q1, b, q2)], q0, "ND")
    det = conversions.nfa_to_dfa(nd)
    assert systems.accepts(det, [a]) and systems.accepts(det, [a, b])
    assert not systems.accepts(det, [b])

    lpn_from_nfa = conversions.nfa_to_petri_net(nd)
    assert len(petrinets.places(lpn_from_nfa.Net)) == 3
    assert systems.accepts(conversions.to_dfa(lpn_from_nfa), [a, b])

    lpn_from_dfa = conversions.dfa_to_petri_net(machine)
    assert len(petrinets.places(lpn_from_dfa.Net)) == 2
    assert conversions.to_dfa(lpn_from_dfa).Size == 2

    # Regular expressions from DFA and NFA
    rx_dfa = conversions.regex_from_dfa(machine)
    rx_via_to = conversions.to_regex(machine)
    assert str(rx_dfa) == str(rx_via_to)
    dfa_back = conversions.regex_to_dfa(rx_dfa)
    assert automata.minimize(dfa_back).Size == 2
    assert automata.minimize(conversions.to_dfa(rx_dfa)).Size == 2

    rx_nfa = conversions.to_regex(nd)
    dfa_from_nfa_rx = conversions.regex_to_dfa(rx_nfa)
    assert systems.accepts(dfa_from_nfa_rx, [a])
    assert systems.accepts(dfa_from_nfa_rx, [a, b])
    assert not systems.accepts(dfa_from_nfa_rx, [b])


def test_conversions_petri_efa_and_teg():
    """Petri net, EFA, and TEG conversions from Model-conversions.md."""
    net, m0 = _buffer_net()
    put_ev = automata.event("put", True)
    get_ev = automata.event("get", False)

    # Petri net -> DFA / NFA / LabeledPetriNet
    g_dfa = conversions.petri_net_to_dfa(
        net, m0, event_of={"put": put_ev, "get": get_ev}, final_markings=[m0], name="BufDFA"
    )
    assert g_dfa.Name == "BufDFA" and g_dfa.Size == 2
    assert systems.accepts(g_dfa, [put_ev, get_ev])
    assert not systems.accepts(g_dfa, [put_ev])

    # Shared labels kept nondeterministic in petri_net_to_nfa
    choice_net = petrinets.build(
        "choice", [("p0", "t1"), ("t1", "p1"), ("p0", "t2"), ("t2", "p2")], places=["p0", "p1", "p2"]
    )
    step_ev = automata.event("step", True)
    choice_nfa = conversions.petri_net_to_nfa(
        choice_net, {"p0": 1}, event_of={"t1": step_ev, "t2": step_ev}
    )
    assert len(systems.states(choice_nfa)) == 3
    assert len(systems.successors(choice_nfa, systems.initial_states(choice_nfa)[0], step_ev)) == 2

    # Partial mapping in petri_net_to_labeled treats omitted transitions as silent (epsilon)
    lpn_partial = conversions.petri_net_to_labeled(net, m0, event_of={"put": put_ev})
    assert petrinets.label(lpn_partial, "put") == put_ev
    assert petrinets.label(lpn_partial, "get").name == "ε"
    assert systems.accepts(conversions.to_dfa(lpn_partial), [put_ev, put_ev])
    assert len(systems.states(conversions.to_nfa(lpn_partial))) == 2

    # DFA -> EFA / EfaSystem and EfaSystem.FromAutomata (Model-conversions.md)
    plant, spec, _, _, _ = _plant_and_spec()
    plant_efa = conversions.dfa_to_efa(plant, name="PlantEfa")
    assert plant_efa.Name == "PlantEfa" and efa.flatten(plant_efa).Size == plant.Size

    single_sys = conversions.dfa_to_efa_system(plant)
    flat_plant, _ = efa.flatten(single_sys)
    assert flat_plant.Size == plant.Size

    composed_sys = conversions.efa_system_from_automata([plant], [spec])
    sup_efa = efa.flattened_supervisor(composed_sys)
    sup_dfa = automata.monolithic_supervisor([plant], [spec])
    assert sup_efa.Size == sup_dfa.Size
    assert automata.isomorphism(automata.minimize(sup_efa), automata.minimize(sup_dfa))

    # TEG <-> Petri net round-trip (Model-conversions.md)
    teg = petrinets.teg_from_arcs([("t1", "t2", 3.0, 0), ("t2", "t1", 1.0, 1)])
    marked_graph, teg_m0 = conversions.teg_to_petri_net(teg)
    assert petrinets.is_marked_graph(marked_graph)
    assert petrinets.token_count(teg_m0) == 1
    holding = {p: teg.HoldingTime(p) for p in teg.Places}
    teg_back = conversions.teg_from_petri_net(marked_graph, teg_m0, holding, name="RoundTripTEG")
    assert teg_back.Name == "RoundTripTEG"
    assert len(petrinets.teg_arcs(teg_back)) == len(petrinets.teg_arcs(teg))


# ---------------------------------------------------------------------------
# ultrades.petrinets (3.1.0 block: 99 public functions)
# ---------------------------------------------------------------------------

_MUTEX_ARCS = [
    ("idle1", "enter1"), ("free", "enter1"), ("enter1", "cs1"),
    ("cs1", "exit1"), ("exit1", "idle1"), ("exit1", "free"),
    ("idle2", "enter2"), ("free", "enter2"), ("enter2", "cs2"),
    ("cs2", "exit2"), ("exit2", "idle2"), ("exit2", "free"),
]


def _mutex_net():
    """Two-process mutual exclusion net from Petri-nets.md / Program.cs."""
    net = petrinets.build(
        "mutex",
        _MUTEX_ARCS,
        places=["idle1", "cs1", "idle2", "cs2", "free"],
    )
    m0 = petrinets.marking_of({"idle1": 1, "idle2": 1, "free": 1}, net)
    return net, m0


def test_petrinets_building_lookup_markings_and_firing():
    """PetriNetBuilder, build, place/transition lookup, markings, omega, and firing."""
    # Fluent builder example from Pipe-operators-and-common-interfaces.md / Petri-nets.md
    res_net = (
        petrinets.builder("Resource")
        .Place("free")
        .Place("busy")
        .Arc("free", "enter")
        .Arc("enter", "busy")
        .Arc("busy", "leave")
        .Arc("leave", "free")
        .Build()
    )
    pmap = petrinets.place_map(res_net)
    tmap = petrinets.transition_map(res_net)
    assert set(pmap.keys()) == {"free", "busy"}
    assert set(tmap.keys()) == {"enter", "leave"}

    assert petrinets.get_place(res_net, "free") == pmap["free"]
    assert petrinets.get_place(res_net, pmap["busy"]) == pmap["busy"]
    with pytest.raises(ValueError):
        petrinets.get_place(res_net, "missing")

    assert petrinets.get_transition(res_net, "enter") == tmap["enter"]
    assert petrinets.get_transition(res_net, tmap["leave"]) == tmap["leave"]
    with pytest.raises(ValueError):
        petrinets.get_transition(res_net, "missing")

    # Marking creation, updates, omega, token queries, formatting
    m0 = petrinets.marking_of([("free", 1), ("busy", 0)], res_net)
    assert petrinets.marking_of(m0, res_net) == m0
    assert petrinets.tokens(m0, "free") == 1
    assert petrinets.tokens(m0, pmap["busy"]) == 0
    assert petrinets.token_count(m0) == 1
    assert petrinets.has_omega(m0) is False
    assert petrinets.marking_to_dict(m0) == {"free": 1}
    assert petrinets.marking_to_dict(m0, include_zeros=True) == {"free": 1, "busy": 0}
    assert "free: 1" in petrinets.format_marking(m0)
    assert "free: 1" in petrinets.format_marking(m0, "R")

    m_upd = petrinets.marking_with(m0, "free", 3, res_net)
    assert petrinets.tokens(m_upd, "free") == 3
    assert petrinets.token_count(m_upd) == 3

    m_omega = petrinets.marking_with(m0, "free", None, res_net)
    assert petrinets.has_omega(m_omega) is True
    assert petrinets.tokens(m_omega, "free") is None
    assert petrinets.token_count(m_omega) is None
    assert petrinets.marking_to_dict(m_omega) == {"free": None}

    # Enabling and firing (single, sequence, list, and disabled)
    assert petrinets.is_enabled(res_net, m0, "enter") is True
    assert petrinets.is_enabled(res_net, m0, "leave") is False
    assert petrinets.try_fire(res_net, m0, "leave") is None
    m1 = petrinets.try_fire(res_net, m0, "enter")
    assert m1 is not None and petrinets.marking_to_dict(m1) == {"busy": 1}
    assert petrinets.fire(res_net, m0, "enter", "leave") == m0
    assert petrinets.fire(res_net, m0, ["enter"]) == m1
    with pytest.raises(Exception):
        petrinets.fire(res_net, m0, "leave")

    # build() helper tested on mutex net
    mutex, mutex_m0 = _mutex_net()
    assert len(petrinets.place_map(mutex)) == 5
    assert petrinets.token_count(mutex_m0) == 3


def test_petrinets_structural_analysis_and_classification():
    """Incidence, invariants, siphons/traps, state equation, and net classes."""
    mutex, m0 = _mutex_net()

    inc = petrinets.incidence(mutex)
    assert len(list(inc.Places)) == 5 and len(list(inc.Transitions)) == 4
    mats = petrinets.incidence_matrices(mutex)
    assert len(mats["places"]) == 5 and len(mats["transitions"]) == 4
    for r in range(5):
        for c in range(4):
            assert mats["C"][r][c] == mats["post"][r][c] - mats["pre"][r][c]

    p_invs = petrinets.place_invariants(mutex)
    assert len(p_invs) == 3
    p_supports = {frozenset(petrinets.invariant_weights(inv).keys()) for inv in p_invs}
    assert p_supports == {
        frozenset({"idle1", "cs1"}),
        frozenset({"idle2", "cs2"}),
        frozenset({"free", "cs1", "cs2"}),
    }
    m1 = petrinets.fire(mutex, m0, "enter1")
    for inv in p_invs:
        assert petrinets.evaluate_invariant(inv, m0) == 1
        assert petrinets.evaluate_invariant(inv, m1) == 1

    t_invs = petrinets.transition_invariants(mutex)
    assert len(t_invs) == 2
    t_supports = {frozenset(petrinets.invariant_weights(inv).keys()) for inv in t_invs}
    assert t_supports == {
        frozenset({"enter1", "exit1"}),
        frozenset({"enter2", "exit2"}),
    }

    assert petrinets.is_conservative(mutex) is True
    assert petrinets.is_consistent(mutex) is True
    assert petrinets.is_covered_by_place_invariants(mutex) is True
    assert petrinets.is_covered_by_transition_invariants(mutex) is True
    assert petrinets.is_structurally_bounded(mutex) is True
    assert petrinets.is_repetitive(mutex) is True

    # Non-conservative, non-consistent, unbounded producer counterexample
    producer = petrinets.build("prod", [("p0", "t0"), ("t0", "p0"), ("t0", "p1")], places=["p0", "p1"])
    assert petrinets.is_conservative(producer) is False
    assert petrinets.is_consistent(producer) is False
    assert petrinets.is_covered_by_place_invariants(producer) is False
    assert petrinets.is_covered_by_transition_invariants(producer) is False
    assert petrinets.is_structurally_bounded(producer) is False
    assert petrinets.is_repetitive(producer) is True

    one_shot = petrinets.build("oneshot", [("p0", "t0"), ("t0", "p1")], places=["p0", "p1"])
    assert petrinets.is_repetitive(one_shot) is False

    # Siphons, traps, empty siphons, Commoner's property
    assert len(petrinets.minimal_siphons(mutex)) == 3
    assert len(petrinets.minimal_traps(mutex)) == 3
    assert petrinets.empty_siphons(mutex, m0) == []
    assert petrinets.is_commoner_satisfied(mutex, m0) is True
    zero_m = petrinets.marking_of({}, mutex)
    assert len(petrinets.empty_siphons(mutex, zero_m)) == 3
    assert petrinets.is_commoner_satisfied(mutex, zero_m) is False

    # State equation: feasible reachable target vs infeasible mutual-exclusion violation
    se_ok = petrinets.state_equation(mutex, m0, m1, max_nodes=100)
    assert se_ok.IsFeasible and se_ok.IsConclusive
    fvec = petrinets.firing_count_vector(se_ok)
    assert fvec["enter1"] == 1 and sum(fvec.values()) == 1

    se_bad = petrinets.state_equation(mutex, m0, {"cs1": 1, "cs2": 1})
    assert not se_bad.IsFeasible and se_bad.IsConclusive

    # Structural net classification hierarchy
    buf, _ = _buffer_net()
    buf_classes = set(petrinets.classify(buf))
    assert {
        "Ordinary",
        "Pure",
        "StateMachine",
        "MarkedGraph",
        "FreeChoice",
        "ExtendedFreeChoice",
        "AsymmetricChoice",
        "Conservative",
        "Consistent",
    } <= buf_classes
    assert petrinets.is_ordinary(buf) is True
    assert petrinets.is_pure(buf) is True
    assert petrinets.is_state_machine(buf) is True
    assert petrinets.is_marked_graph(buf) is True
    assert petrinets.is_free_choice(buf) is True
    assert petrinets.is_extended_free_choice(buf) is True
    assert petrinets.is_asymmetric_choice(buf) is True

    weighted = petrinets.build("w", [("p0", "t0", 2), ("t0", "p0", 2)], places=["p0"])
    assert petrinets.is_ordinary(weighted) is False
    assert petrinets.is_pure(weighted) is False

    assert petrinets.is_state_machine(mutex) is False
    assert petrinets.is_marked_graph(mutex) is False
    assert petrinets.is_free_choice(mutex) is False

    efc = petrinets.build(
        "efc",
        [("p1", "t1"), ("p1", "t2"), ("p2", "t1"), ("p2", "t2"), ("t1", "p1"), ("t2", "p2")],
        places=["p1", "p2"],
    )
    assert petrinets.is_free_choice(efc) is False
    assert petrinets.is_extended_free_choice(efc) is True
    assert petrinets.is_asymmetric_choice(efc) is True

    ac = petrinets.build(
        "ac",
        [("p1", "t1"), ("p2", "t1"), ("p2", "t2"), ("t1", "p1"), ("t2", "p2")],
        places=["p1", "p2"],
    )
    assert petrinets.is_extended_free_choice(ac) is False
    assert petrinets.is_asymmetric_choice(ac) is True

    non_ac = petrinets.build(
        "non_ac",
        [("p1", "t1"), ("p1", "t2"), ("p2", "t2"), ("p2", "t3"), ("t1", "p1"), ("t2", "p1"), ("t3", "p2")],
        places=["p1", "p2"],
    )
    assert petrinets.is_asymmetric_choice(non_ac) is False


def test_petrinets_behavioural_analysis_and_system():
    """Reachability, coverability, boundedness, liveness, deadlocks, home markings, system view."""
    mutex, m0 = _mutex_net()

    rg = petrinets.reachability_graph(mutex, m0)
    assert len(petrinets.graph_markings(rg)) == 3
    assert len(petrinets.graph_edges(rg)) == 4
    with pytest.raises(systems.StateSpaceLimitExceededException):
        petrinets.reachability_graph(mutex, m0, max_markings=2)

    assert petrinets.try_reachability_graph(mutex, m0, max_markings=10) is not None
    assert petrinets.try_reachability_graph(mutex, m0, max_markings=2) is None

    mcg = petrinets.minimal_coverability_graph(mutex, m0)
    assert mcg.IsBounded is True
    assert petrinets.is_bounded(mutex, m0) is True
    assert petrinets.is_safe(mutex, m0) is True
    assert petrinets.is_k_bounded(mutex, m0, 1) is True
    assert petrinets.bound(mutex, m0) == 1
    assert petrinets.bound(mutex, m0, "free") == 1

    assert petrinets.liveness(mutex, m0, "enter1") == "L4Live"
    levels = petrinets.liveness_levels(mutex, m0)
    assert levels == {"enter1": "L4Live", "exit1": "L4Live", "enter2": "L4Live", "exit2": "L4Live"}
    assert petrinets.is_live(mutex, m0) is True
    assert petrinets.is_deadlock_free(mutex, m0) is True
    assert petrinets.is_deadlock_free(mutex, m0, max_markings=100) is True
    assert petrinets.is_reversible(mutex, m0) is True
    assert petrinets.deadlocks(mutex, m0) == []
    assert len(petrinets.home_markings(mutex, m0)) == 3

    # 2-bounded (not safe) buffer
    buf, _ = _buffer_net()
    assert petrinets.is_safe(buf, {"empty": 2}) is False
    assert petrinets.is_k_bounded(buf, {"empty": 2}, 1) is False
    assert petrinets.is_k_bounded(buf, {"empty": 2}, 2) is True
    assert petrinets.bound(buf, {"empty": 2}) == 2

    # Unbounded net coverability graph introduces omega
    unb = petrinets.build("unb", [("p0", "t0"), ("t0", "p0"), ("t0", "p1")], places=["p0", "p1"])
    um0 = petrinets.marking_of({"p0": 1}, unb)
    umcg = petrinets.minimal_coverability_graph(unb, um0)
    assert umcg.IsBounded is False
    assert any(petrinets.has_omega(m) for m in petrinets.graph_markings(umcg))
    assert petrinets.is_bounded(unb, um0) is False
    assert petrinets.bound(unb, um0) is None
    assert petrinets.bound(unb, um0, "p0") == 1
    assert petrinets.bound(unb, um0, "p1") is None
    assert petrinets.is_live(unb, um0) is None
    assert petrinets.liveness(unb, um0, "t0") == "Unknown"

    # Deadlocking net with L1 and L0Dead transitions
    dead_net = petrinets.build(
        "deadnet",
        [("p0", "t1"), ("t1", "p1"), ("p2", "t_dead"), ("t_dead", "p2")],
        places=["p0", "p1", "p2"],
    )
    dm0 = petrinets.marking_of({"p0": 1}, dead_net)
    assert petrinets.liveness(dead_net, dm0, "t1") == "L1"
    assert petrinets.liveness(dead_net, dm0, "t_dead") == "L0Dead"
    assert petrinets.is_live(dead_net, dm0) is False
    assert petrinets.is_deadlock_free(dead_net, dm0) is False
    assert petrinets.is_reversible(dead_net, dm0) is False
    dead_list = petrinets.deadlocks(dead_net, dm0)
    assert len(dead_list) == 1 and petrinets.marking_to_dict(dead_list[0]) == {"p1": 1}
    homes = petrinets.home_markings(dead_net, dm0)
    assert len(homes) == 1 and petrinets.marking_to_dict(homes[0]) == {"p1": 1}

    # PetriNetSystem view with final markings
    ps = petrinets.petri_system(mutex, m0, final_markings=[m0], name="MutexSystem")
    assert ps.Name == "MutexSystem"
    assert len(systems.reachable(ps)) == 3
    assert systems.is_nonblocking(ps) is True
    assert systems.accepts(ps, ["enter1", "exit1"]) is True
    assert systems.accepts(ps, ["enter1"]) is False


def test_petrinets_extended_complementary_and_labeled():
    """Inhibitor/reset arcs, capacities, complementary places, and LabeledPetriNet."""
    mutex, m0 = _mutex_net()

    # Inhibitor arc disables enter1 while free >= 1; reset arc empties idle1 when enter2 fires
    inh = petrinets.inhibitor_arc("free", "enter1", threshold=1, net=mutex)
    rst = petrinets.reset_arc("enter2", "idle1", net=mutex)
    ext = petrinets.extended_petri_net(
        mutex,
        inhibitor_arcs=[inh],
        reset_arcs=[rst],
        capacities={"free": 2},
        name="ExtMutex",
    )
    assert ext.Name == "ExtMutex"
    assert [str(t) for t in petrinets.enabled_transitions(ext, m0)] == ["enter2"]
    after_enter2 = petrinets.fire(ext, m0, "enter2")
    assert petrinets.tokens(after_enter2, "idle1") == 0
    assert petrinets.tokens(after_enter2, "cs2") == 1

    ext_reach = petrinets.reachable_markings(ext, m0)
    plain_reach = petrinets.reachable_markings(mutex, m0)
    assert len(plain_reach) == 3
    assert len(ext_reach) == 3

    # Complementary-place transformation enforces capacity 2 on free
    comp_net, comp_m0 = petrinets.with_complementary_places(mutex, {"free": 2}, m0)
    assert len(petrinets.places(comp_net)) == 6
    assert petrinets.token_count(comp_m0) == 4
    assert petrinets.bound(comp_net, comp_m0, "free") <= 2

    # LabeledPetriNet with labelled, shared, and silent transitions
    buf, buf_m0 = _buffer_net()
    put_ev = automata.event("put", True)
    lpn = petrinets.labeled_petri_net(buf, {"put": put_ev}, buf_m0, final_markings=[buf_m0], name="LPN")
    assert lpn.Name == "LPN"
    assert petrinets.label(lpn, "put") == put_ev
    assert petrinets.label(lpn, "get").name == "ε"
    assert [str(t) for t in petrinets.transitions_labelled(lpn, put_ev)] == ["put"]


def test_petrinets_gmec_supervision():
    """GMEC place-invariant monitors and Moody-Antsaklis admissible transformation."""
    mutex, m0 = _mutex_net()
    constraint = petrinets.gmec({"cs1": 1, "idle2": 1}, 1, mutex)
    assert petrinets.gmec_is_satisfied(constraint, m0) is True
    assert petrinets.gmec_is_satisfied(constraint, {"cs1": 1, "idle2": 1}) is False

    mon = petrinets.add_monitors(mutex, m0, constraint)
    assert len(list(mon.MonitorPlaces)) == 1
    assert petrinets.is_admissible(mon, ["exit1"]) is True

    # Ring example from Petri-nets.md: M(p4) <= 1 with uncontrollable t2, t3
    ring = petrinets.build(
        "ring",
        [
            ("p1", "t1"), ("t1", "p2"),
            ("p2", "t2"), ("t2", "p3"),
            ("p3", "t3"), ("t3", "p4"),
            ("p4", "t4"), ("t4", "p1"),
        ],
        places=["p1", "p2", "p3", "p4"],
    )
    rm0 = petrinets.marking_of({"p1": 2}, ring)
    g_p4 = petrinets.gmec({"p4": 1}, 1, ring)
    g_p3 = petrinets.gmec({"p3": 1}, 1, ring)

    raw_mon = petrinets.add_monitors(ring, rm0, g_p4)
    assert petrinets.is_admissible(raw_mon, ["t2", "t3"]) is False

    adm = petrinets.make_admissible(ring, rm0, g_p4, ["t2", "t3"], unobservable=[], max_nodes=1000)
    assert adm.IsFound and adm.IsConclusive
    sup = adm.Supervise()
    assert petrinets.is_admissible(sup, ["t2", "t3"], unobservable=[]) is True
    for m in petrinets.reachable_markings(sup.ControlledNet, sup.ControlledInitialMarking):
        assert petrinets.gmec_is_satisfied(g_p4, m) is True

    all_mon = petrinets.add_admissible_monitors(ring, rm0, ["t2", "t3"], None, g_p4, g_p3)
    assert len(list(all_mon.MonitorPlaces)) == 2
    assert petrinets.is_admissible(all_mon, ["t2", "t3"]) is True


def test_petrinets_fault_diagnosis():
    """Basis-marking diagnosis, minimal explanations, online observer, and BRG."""
    # Ambiguous faulty net exhibiting all four Cabasino-Giua-Seatzu diagnosis states
    net = petrinets.build(
        "diag",
        [
            ("p0", "ta"), ("ta", "p1"),
            ("p0", "tu"), ("tu", "p2"), ("p2", "tc1"), ("tc1", "p4"),
            ("p0", "f"), ("f", "p3"), ("p3", "tc2"), ("tc2", "p4"),
            ("p3", "tb"), ("tb", "p5"),
        ],
        places=["p0", "p1", "p2", "p3", "p4", "p5"],
    )
    a, b, c = automata.event("a"), automata.event("b"), automata.event("c")
    labelled = petrinets.labeled_petri_net(
        net, {"ta": a, "tb": b, "tc1": c, "tc2": c}, {"p0": 1}
    )
    diagnoser = petrinets.basis_marking_diagnoser(labelled, {"F1": ["f"]})

    assert petrinets.diagnose(diagnoser, []) == {"F1": "FaultPossible"}
    assert petrinets.diagnose(diagnoser, [a]) == {"F1": "NoFault"}
    assert petrinets.diagnose(diagnoser, [c]) == {"F1": "FaultUncertain"}
    assert petrinets.diagnose(diagnoser, [b]) == {"F1": "FaultCertain"}

    basis_after_b = petrinets.consistent_basis_markings(diagnoser, [b])
    assert len(basis_after_b) >= 1

    expl = petrinets.minimal_explanations(diagnoser, {"p0": 1}, "tb")
    assert expl == [{"f": 1}]

    observer = petrinets.diagnosis_observer(diagnoser)
    assert petrinets.observer_diagnosis(observer) == {"F1": "FaultPossible"}
    updated = petrinets.observe(observer, b)
    assert len(updated) >= 1
    assert petrinets.observer_diagnosis(observer) == {"F1": "FaultCertain"}

    brg = petrinets.basis_reachability_graph(diagnoser)
    assert petrinets.diagnose(brg, [a]) == {"F1": "NoFault"}
    assert petrinets.diagnose(brg, [c]) == {"F1": "FaultUncertain"}
    assert petrinets.diagnose(brg, [b]) == {"F1": "FaultCertain"}


def test_petrinets_s3pr_deadlock_prevention():
    """S3PR deadlock prevention example from Petri-nets.md / Program.cs."""
    arcs = [
        ("p10", "t11"), ("r1", "t11"), ("t11", "p11"),
        ("p11", "t12"), ("r2", "t12"), ("t12", "p12"), ("t12", "r1"),
        ("p12", "t13"), ("t13", "p10"), ("t13", "r2"),
        ("p20", "t21"), ("r2", "t21"), ("t21", "p21"),
        ("p21", "t22"), ("r1", "t22"), ("t22", "p22"), ("t22", "r2"),
        ("p22", "t23"), ("t23", "p20"), ("t23", "r1"),
    ]
    net = petrinets.build(
        "s3pr",
        arcs,
        places=["p10", "p11", "p12", "p20", "p21", "p22", "r1", "r2"],
    )
    m0 = petrinets.marking_of({"p10": 1, "p20": 1, "r1": 1, "r2": 1}, net)
    assert petrinets.is_deadlock_free(net, m0) is False

    s3 = petrinets.s3pr_net(
        net,
        idle_places=["p10", "p20"],
        operation_places=["p11", "p12", "p21", "p22"],
        resource_places=["r1", "r2"],
        m0=m0,
    )
    siphons = petrinets.strict_minimal_siphons(s3)
    assert len(siphons) == 1
    comp = petrinets.complementary_set(s3, siphons[0])
    assert {str(p) for p in comp} == {"p11", "p21"}

    prevention = petrinets.prevent_deadlocks(s3, verify_liveness=True)
    assert len(list(prevention.MonitorPlaces)) == 1
    assert prevention.IsLive is True
    assert petrinets.is_deadlock_free(prevention.ControlledNet, prevention.InitialMarking) is True


def test_petrinets_gspn_and_timed_event_graphs():
    """GSPN steady-state analysis (Petri-nets.md) and core Timed Event Graphs."""
    # Machine GSPN: fail rate 1.0, repair rate 3.0 -> P(up) = 3/4, P(down) = 1/4
    machine_net = petrinets.build(
        "machine",
        [("up", "fail"), ("fail", "down"), ("down", "repair"), ("repair", "up")],
        places=["up", "down"],
    )
    model = petrinets.gspn(machine_net, timed={"fail": 1.0, "repair": 3.0})
    sol = petrinets.solve_gspn(model, {"up": 1}, method="Direct")
    assert {"Auto", "Direct", "Iterative"} <= set(petrinets.gspn_methods())
    assert petrinets.mean_tokens(sol, "up") == pytest.approx(0.75)
    assert petrinets.throughput(sol, "fail") == pytest.approx(0.75)
    assert petrinets.probability(sol, {"up": 1}) == pytest.approx(0.75)
    assert petrinets.probability(sol, lambda m: petrinets.tokens(m, "down") == 1) == pytest.approx(0.25)
    dist = petrinets.steady_state(sol)
    assert len(dist) == 2 and sum(prob for _, prob in dist) == pytest.approx(1.0)

    # GSPN with immediate transitions (vanishing marking), marking-dependent rate, infinite server
    imm_net = petrinets.build(
        "imm_gspn",
        [
            ("p0", "t_go"), ("t_go", "p1"),
            ("p1", "imm_loop"), ("imm_loop", "p0"),
            ("p1", "imm_work"), ("imm_work", "p2"),
            ("p2", "t_done"), ("t_done", "p0"),
        ],
        places=["p0", "p1", "p2"],
    )
    imm_model = petrinets.gspn(
        imm_net,
        timed={"t_go": lambda m: 2.0, "t_done": 1.0},
        immediate={"imm_loop": (1.0, 1), "imm_work": (3.0, 1)},
        infinite_server=["t_go"],
    )
    imm_sol = petrinets.solve_gspn(
        imm_model, {"p0": 1}, method="Iterative", tolerance=1e-10, max_iterations=10_000
    )
    assert petrinets.mean_tokens(imm_sol, "p0") == pytest.approx(0.4, abs=1e-6)
    assert petrinets.mean_tokens(imm_sol, "p1") == pytest.approx(0.0, abs=1e-6)
    assert petrinets.mean_tokens(imm_sol, "p2") == pytest.approx(0.6, abs=1e-6)
    assert petrinets.throughput(imm_sol, "t_go") == pytest.approx(0.8, abs=1e-6)

    # Core Timed Event Graphs (Petri-nets.md) + max-plus bridge
    buf, buf_m0 = _buffer_net()
    teg_direct = petrinets.timed_event_graph(
        buf, buf_m0, holding_times={"empty": 3.0, "full": 1.0}, firing_times={"put": 0.5}, name="BufTEG"
    )
    assert teg_direct.Name == "BufTEG"
    assert len(petrinets.teg_arcs(teg_direct)) == 2

    teg_ok, err_ok = petrinets.try_timed_event_graph(buf, buf_m0, {"empty": 3.0, "full": 1.0})
    assert teg_ok is not None and err_ok is None

    mutex, mutex_m0 = _mutex_net()
    teg_bad, err_bad = petrinets.try_timed_event_graph(mutex, mutex_m0, {})
    assert teg_bad is None and "marked graph" in err_bad

    teg_arcs_built = petrinets.teg_from_arcs(
        [("t1", "t2", 3.0, 0), ("t2", "t1", 1.0, 1)],
        firing_times={"t1": 0.5},
        name="ArcsTEG",
    )
    assert teg_arcs_built.Name == "ArcsTEG"
    arc_list = petrinets.teg_arcs(teg_arcs_built)
    assert len(arc_list) == 2

    mg, mg_m0 = petrinets.teg_to_petri_net(teg_arcs_built)
    assert petrinets.is_marked_graph(mg) and petrinets.token_count(mg_m0) == 1
    holding = {p: teg_arcs_built.HoldingTime(p) for p in teg_arcs_built.Places}
    teg_roundtrip = petrinets.teg_from_petri_net(mg, mg_m0, holding, firing_times={"t1": 0.5})
    assert len(petrinets.teg_arcs(teg_roundtrip)) == 2

    mp_teg = petrinets.to_maxplus_teg(teg_arcs_built)
    # Cycle delay = holding(3.0) + firing(0.5) + holding(1.0) = 4.5 with 1 token -> cycle time 4.5
    assert maxplus.cycle_time(mp_teg) == pytest.approx(4.5)
