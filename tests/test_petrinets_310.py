"""UltraDES 3.1.0 Petri net analyses, supervision, diagnosis, GSPN and TEGs."""
import pytest

import ultrades.automata as A
import ultrades.conversions as C
import ultrades.petrinets as pn
import ultrades.pipes as P
import ultrades.systems as S

MUTEX_ARCS = [
    ("idle1", "enter1"), ("free", "enter1"), ("enter1", "cs1"), ("cs1", "exit1"), ("exit1", "idle1"), ("exit1", "free"),
    ("idle2", "enter2"), ("free", "enter2"), ("enter2", "cs2"), ("cs2", "exit2"), ("exit2", "idle2"), ("exit2", "free"),
]


@pytest.fixture()
def mutex():
    net = pn.build("mutex", MUTEX_ARCS, places=["idle1", "cs1", "idle2", "cs2", "free"])
    return net, pn.marking_of({"idle1": 1, "idle2": 1, "free": 1}, net)


def _buffer():
    return pn.build("buffer", [("empty", "put"), ("put", "full"), ("full", "get"), ("get", "empty")], places=["empty", "full"])


def test_markings(mutex):
    net, m0 = mutex
    assert pn.marking_to_dict(m0) == {"idle1": 1, "idle2": 1, "free": 1}
    assert pn.token_count(m0) == 3
    assert pn.tokens(m0, "free") == 1
    assert not pn.has_omega(m0)
    assert pn.is_enabled(net, m0, "enter1")
    assert pn.try_fire(net, m0, "exit1") is None
    m1 = pn.fire(net, m0, "enter1")
    assert pn.marking_to_dict(m1) == {"cs1": 1, "idle2": 1}


def test_structural_analysis(mutex):
    net, m0 = mutex
    assert len(pn.incidence_matrices(net)["C"]) == 5
    invariants = pn.place_invariants(net)
    assert len(invariants) == 3
    assert sorted(pn.evaluate_invariant(i, m0) for i in invariants) == [1, 1, 1]
    assert len(pn.transition_invariants(net)) == 2
    assert pn.is_conservative(net) and pn.is_consistent(net)
    assert pn.is_structurally_bounded(net) and pn.is_repetitive(net)
    assert len(pn.minimal_siphons(net)) == 3 and len(pn.minimal_traps(net)) == 3
    assert pn.is_ordinary(net) and pn.is_pure(net) and not pn.is_state_machine(net)
    assert pn.classify(net) is not None


def test_state_equation(mutex):
    net, m0 = mutex
    solution = pn.state_equation(net, m0, pn.fire(net, m0, "enter1"))
    assert solution.IsFeasible
    assert sum(pn.firing_count_vector(solution).values()) == 1


def test_behavioural_analysis(mutex):
    net, m0 = mutex
    rg = pn.reachability_graph(net, m0)
    assert rg.MarkingCount == 3 and len(pn.graph_edges(rg)) == 4
    assert pn.minimal_coverability_graph(net, m0).IsBounded
    assert pn.is_bounded(net, m0) and pn.is_safe(net, m0) and pn.is_k_bounded(net, m0, 1)
    assert pn.bound(net, m0) == 1
    assert pn.is_live(net, m0) and pn.is_deadlock_free(net, m0) and pn.is_reversible(net, m0)
    assert pn.deadlocks(net, m0) == []
    assert len(pn.home_markings(net, m0)) == 3
    assert pn.empty_siphons(net, m0) == [] and pn.is_commoner_satisfied(net, m0)
    assert len(pn.liveness_levels(net, m0)) == 4


def test_petri_runs_and_system_view(mutex):
    net, m0 = mutex
    system = pn.petri_system(net, m0)
    assert (P.start(system) | "enter1" | "exit1").is_defined
    run = P.start(net, m0) | "enter1" | "enter2"
    assert not run.is_defined and str(run.failed_label) == "enter2"
    assert len(S.reachable(system)) == 3 and S.is_nonblocking(system)


def test_extended_and_complementary_nets(mutex):
    net, m0 = mutex
    ext = pn.extended_petri_net(net, inhibitor_arcs=[("free", "enter1", 1)], reset_arcs=[("enter1", "idle1")], capacities={"free": 2})
    assert [str(t) for t in pn.enabled_transitions(ext, m0)] == ["enter2"]
    assert len(pn.reachable_markings(ext, m0)) >= 1
    bounded, m0c = pn.with_complementary_places(net, {"free": 2}, m0)
    assert len(pn.places(bounded)) == 6 and sum(pn.marking_to_dict(m0c).values()) == 4


def test_gmec_supervision(mutex):
    net, m0 = mutex
    constraint = pn.gmec({"cs1": 1, "idle2": 1}, 1, net)
    assert pn.gmec_is_satisfied(constraint, m0)
    result = pn.add_monitors(net, m0, constraint)
    assert len(list(result.MonitorPlaces)) == 1
    ring = pn.build("ring", [("p1", "t1"), ("t1", "p2"), ("p2", "t2"), ("t2", "p3"), ("p3", "t3"), ("t3", "p4"), ("p4", "t4"), ("t4", "p1")],
                    places=["p1", "p2", "p3", "p4"])
    rm0 = pn.marking_of({"p1": 2}, ring)
    admissible = pn.make_admissible(ring, rm0, pn.gmec({"p4": 1}, 1, ring), ["t2", "t3"])
    assert admissible.IsFound
    assert pn.is_admissible(admissible.Supervise(), ["t2", "t3"])


def test_labelled_nets_and_conversions():
    buf = _buffer()
    lpn = pn.labeled_petri_net(buf, {"put": A.event("put"), "get": A.event("get", False)}, {"empty": 1})
    assert str(pn.label(lpn, "put")) == "put"
    assert len(pn.transitions_labelled(lpn, A.event("put"))) == 1
    assert C.to_dfa(lpn).Size == 2
    assert C.petri_net_to_dfa(buf, {"empty": 1}).Size == 2
    assert C.petri_net_to_nfa(buf, {"empty": 1}) is not None
    assert C.petri_net_to_labeled(buf, {"empty": 1}) is not None


def test_diagnosis():
    net = pn.build("faulty", [("p0", "ta"), ("ta", "p1"), ("p0", "f"), ("f", "p2"), ("p2", "tb"), ("tb", "p3")], places=["p0", "p1", "p2", "p3"])
    a, b = A.event("a"), A.event("b")
    labelled = pn.labeled_petri_net(net, {"ta": a, "tb": b}, {"p0": 1})
    diagnoser = pn.basis_marking_diagnoser(labelled, {"F1": ["f"]})
    assert "Certain" in str(pn.diagnose(diagnoser, [b]))
    assert "Certain" not in str(pn.diagnose(diagnoser, [a]))
    observer = pn.diagnosis_observer(diagnoser)
    pn.observe(observer, b)
    assert "Certain" in str(pn.observer_diagnosis(observer))
    assert "Certain" in str(pn.diagnose(pn.basis_reachability_graph(diagnoser), [b]))
    assert len(pn.consistent_basis_markings(diagnoser, [b])) >= 1


def test_s3pr_deadlock_prevention():
    arcs = [("p10", "t11"), ("r1", "t11"), ("t11", "p11"), ("p11", "t12"), ("r2", "t12"), ("t12", "p12"), ("t12", "r1"), ("p12", "t13"),
            ("t13", "p10"), ("t13", "r2"), ("p20", "t21"), ("r2", "t21"), ("t21", "p21"), ("p21", "t22"), ("r1", "t22"), ("t22", "p22"),
            ("t22", "r2"), ("p22", "t23"), ("t23", "p20"), ("t23", "r1")]
    net = pn.build("s3pr", arcs, places=["p10", "p11", "p12", "p20", "p21", "p22", "r1", "r2"])
    m0 = pn.marking_of({"p10": 1, "p20": 1, "r1": 1, "r2": 1}, net)
    s3 = pn.s3pr_net(net, ["p10", "p20"], ["p11", "p12", "p21", "p22"], ["r1", "r2"], m0)
    siphons = pn.strict_minimal_siphons(s3)
    assert len(siphons) == 1 and pn.complementary_set(s3, siphons[0])
    prevention = pn.prevent_deadlocks(s3, verify_liveness=True)
    assert len(list(prevention.MonitorPlaces)) == 1 and prevention.IsLive


def test_gspn():
    net = pn.build("machine", [("up", "fail"), ("fail", "down"), ("down", "repair"), ("repair", "up")], places=["up", "down"])
    solution = pn.solve_gspn(pn.gspn(net, timed={"fail": 1.0, "repair": 3.0}), {"up": 1})
    assert pn.mean_tokens(solution, "up") == pytest.approx(0.75)
    assert pn.throughput(solution, "fail") == pytest.approx(0.75)
    assert pn.probability(solution, {"up": 1}) == pytest.approx(0.75)
    assert pn.probability(solution, lambda m: pn.tokens(m, "down") == 1) == pytest.approx(0.25)
    assert len(pn.steady_state(solution)) == 2
    assert {"Auto", "Direct", "Iterative"} <= set(pn.gspn_methods())
    marking_dependent = pn.gspn(net, timed={"fail": lambda m: 1.0, "repair": 3.0})
    assert pn.mean_tokens(pn.solve_gspn(marking_dependent, {"up": 1}, method="Direct"), "up") == pytest.approx(0.75)


def test_timed_event_graphs(mutex):
    net, m0 = mutex
    graph, reason = pn.try_timed_event_graph(net, m0, {})
    assert graph is None and "marked graph" in reason
    teg = pn.teg_from_arcs([("t1", "t2", 3.0, 0), ("t2", "t1", 1.0, 1)])
    assert len(pn.teg_arcs(teg)) == 2
    petri, marking = pn.teg_to_petri_net(teg)
    assert sum(pn.marking_to_dict(marking).values()) == 1
    back = pn.teg_from_petri_net(petri, marking, {p: teg.HoldingTime(p) for p in teg.Places})
    assert len(pn.teg_arcs(back)) == 2
    buf = _buffer()
    assert len(pn.teg_arcs(pn.timed_event_graph(buf, {"empty": 1}, {"empty": 3, "full": 1}))) == 2
