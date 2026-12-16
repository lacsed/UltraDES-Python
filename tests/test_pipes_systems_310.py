"""UltraDES 3.1.0: pipes, transition-system interfaces and automaton helpers."""
import pytest

import ultrades.automata as A
import ultrades.pipes as P
import ultrades.systems as S


def _g():
    s0, s1 = A.state("i", True), A.state("w")
    a, b = A.event("a"), A.event("b", False)
    return A.dfa([(s0, a, s1), (s1, b, s0)], s0, "G"), a, b


def test_event_parsing_and_deconstruction():
    e = A.parse_event("a:u")
    assert str(e) == "a" and not e.controllable
    assert A.try_parse_event("") is None
    assert "b" in A.format_event(A.event("b", False))
    assert A.deconstruct_event(A.event("x"))[0] == "x"


def test_step_execute_and_enabled_events():
    G, a, b = _g()
    assert [str(e) for e in A.enabled_events(G, "i")] == ["a"]
    assert str(A.step(G, "i", "a")) == "w"
    assert A.step(G, "i", "b") is None
    assert str(A.execute(G, "a", "b")) == "i"
    assert A.try_execute(G, ["a", "a"]) == (False, None)
    ok, state = A.try_execute(G, [a, b])
    assert ok and str(state) == "i"


def test_automaton_conversions():
    G, _, _ = _g()
    assert A.to_nfa(G) is not None
    assert A.to_petri_net(G) is not None
    assert A.to_efa(G) is not None
    assert A.to_efa_system(G) is not None


def test_lenient_pipe_runs():
    G, a, _ = _g()
    r = P.start(G) | a | "b"
    assert r.is_defined and r.is_marked
    assert [str(x) for x in r.trace] == ["a", "b"]
    bad = P.start(G) | ["a", "a"]
    assert not bad.is_defined and bad.has_failed
    assert str(bad.failed_label) == "a"
    assert str((P.start_at(G, "w") | "b").state) == "i"


def test_strict_pipe_raises():
    G, _, _ = _g()
    assert str((P.start(G) >> "a").state) == "w"
    with pytest.raises(Exception):
        P.start(G) >> "a" >> "a"


def test_execute_helpers():
    G, _, _ = _g()
    assert str(P.execute(G, ["a", "b"])) == "i"
    assert P.try_execute(G, ["a", "a"]) == (False, None)


def test_interfaces_and_generic_algorithms():
    G, _, _ = _g()
    names = S.interfaces(G)
    assert "IDiscreteEventSystem" in names
    assert S.is_discrete_event_system(G)
    assert len(S.reachable(G)) == 2
    assert S.is_nonblocking(G) and S.is_reversible(G) and S.is_deadlock_free(G)
    assert S.deadlocks(G) == []
    assert S.accepts(G, ["a", "b"]) and not S.accepts(G, ["a"])
    assert S.generates(G, ["a"]) and not S.generates(G, ["b"])
    assert len(S.strongly_connected_components(G)) == 1
    assert S.reachability_graph(G) is not None


def test_finite_transition_system():
    fts = S.finite_transition_system("F", [0, 1], [0], ["x"], [(0, "x", 1), (1, "x", 0)], [0])
    assert len(S.reachable(fts)) == 2
    run = P.start_set(fts) | "x"
    assert not run.is_empty and not run.contains_marked
    assert [str(s) for s in run.states] == ["1"]
    assert (run | "x").contains_marked
