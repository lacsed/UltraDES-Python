"""Comprehensive public-API coverage tests for UltraDES-Python 3.1.0.

Covers every public function (no leading underscore, defined in the module
itself) of:
- ``ultrades.pipes``
- ``ultrades.systems``
- ``ultrades.conversions``
- ``ultrades.automata`` (3.1.0 block from ``parse_event`` to end)

Examples follow the UltraDES 3.1.0 wiki pages:
``Pipe-operators-and-common-interfaces.md``, ``Model-conversions.md``, and
``Petri-nets.md``.
"""
from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Dict, Set, Tuple

import pytest

import ultrades.automata as automata
import ultrades.conversions as conversions
import ultrades.efa as efa
import ultrades.petrinets as petrinets
import ultrades.pipes as pipes
import ultrades.systems as systems
import ultrades.timed as timed


# ---------------------------------------------------------------------------
# Inspect-based public-API discovery and coverage guard
# ---------------------------------------------------------------------------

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
    automata_start = inspect.getsourcelines(automata.parse_event)[1]
    return {
        "ultrades.pipes": _discover_module_functions(pipes),
        "ultrades.systems": _discover_module_functions(systems),
        "ultrades.conversions": _discover_module_functions(conversions),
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
