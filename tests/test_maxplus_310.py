"""UltraDES.MaxPlus 3.1.0 bindings."""
import pytest

import ultrades.automata as A
import ultrades.maxplus as mp
import ultrades.petrinets as pn


@pytest.fixture()
def a():
    return mp.matrix([[3, 7], [2, 4]])


def test_scalars():
    assert str(mp.maxplus(3) + mp.maxplus(5)) == "5"
    assert str(mp.maxplus(3) * mp.maxplus(5)) == "8"
    assert mp.to_float(mp.EPSILON) == float("-inf")
    assert str(mp.maxplus(None)) == "ε" and str(mp.maxplus("e")) == "e"
    assert str(mp.minplus(3) + mp.minplus(5)) == "3"


def test_vectors_and_matrices(a):
    v = mp.vector([1, None])
    assert mp.to_list(a * v) == [4.0, 3.0]
    assert str(mp.parse_vector("[1 ε]")) == "[1 ε]"
    assert str(mp.unit_vector(2)) == "[e e]"
    assert str(mp.basis_vector(3, 1)) == "[ε e ε]"
    assert mp.to_lists(mp.power(a, 2)) == [[9.0, 11.0], [6.0, 9.0]]
    assert mp.to_lists(mp.transpose(a)) == [[3.0, 2.0], [7.0, 4.0]]
    assert str(mp.identity(2)) == "[e ε; ε e]"
    assert mp.to_lists(mp.parse_matrix("[1 2; 3 4]")) == [[1.0, 2.0], [3.0, 4.0]]


def test_kleene_star_and_residuation(a):
    neg = mp.matrix([[-1, None], [None, -2]])
    assert str(mp.star(neg)) == "[e ε; ε e]"
    assert str(mp.plus(neg)) == "[-1 ε; ε -2]"
    assert mp.star(a) is None  # positive circuit: A* diverges
    assert mp.to_list(mp.solve_fixed_point(neg, mp.vector([0, 0]))) == [0.0, 0.0]
    assert mp.to_list(mp.greatest_subsolution(a, mp.vector([10, 10]))) == [7.0, 3.0]
    assert mp.to_list(mp.solve_exactly(a, a * mp.vector([1, 2]))) == [4.0, 2.0]
    assert str(mp.left_divide(a, a)) == "[e 2; -4 e]"


def test_spectral_theory(a):
    assert mp.eigenvalue(a) == pytest.approx(4.5)
    assert mp.howard(a)["cycle_time"] == [4.5, 4.5]
    assert mp.cycle_time_vector(a) == [4.5, 4.5]
    assert mp.cyclicity(a) == 2
    assert mp.transient(a)["cyclicity"] == 2
    assert mp.is_irreducible(a)
    assert mp.strongly_connected_components(a) == [[0, 1]]
    assert mp.critical_graph(a)["nodes"] == [0, 1]
    assert mp.precedence_graph(a)["strongly_connected"]


def test_linear_systems():
    system = mp.linear_system("[3 7; 2 4]", "[1; ε]", "[ε 0]")
    trajectory = mp.simulate(system, [0, 0], [[0], [10]])
    assert trajectory[1] == ([7.0, 4.0], [4.0])
    assert len(mp.impulse_response(system, 5)) == 5
    assert mp.just_in_time_input(system, [[20], [30]])[0] == [27.0]
    assert mp.series(system, system).StateCount == 4
    assert mp.parallel(system, system).StateCount == 4
    assert mp.feedback(system, [[None]]).StateCount == 2


def test_timed_event_graph():
    teg = mp.timed_event_graph(["t1", "t2"], [mp.teg_place("p12", "t1", "t2", 3, 0), ("p21", "t2", "t1", 2, 1)], None, ["t2"])
    assert teg.IsLive
    assert mp.cycle_time(teg) == pytest.approx(5.0)
    assert len(mp.implicit_matrices(teg)) == 2
    assert mp.to_first_order_system(teg).StateCount == 2
    core = pn.teg_from_arcs([("t1", "t2", 3, 0), ("t2", "t1", 2, 1)])
    assert mp.cycle_time(pn.to_maxplus_teg(core)) == pytest.approx(5.0)


def test_heaps_of_pieces():
    ea, eb = A.event("a"), A.event("b")
    model = mp.heap_model(["r1", "r2"], {ea: mp.task(1, "r1"), eb: mp.task(2, "r1", "r2")})
    assert mp.height(model, [ea, eb]) == pytest.approx(3.0)
    assert mp.upper_contour(model, [ea, eb]) == [3.0, 3.0]
    assert str(mp.morphism(model, ea)) == "[1 ε; ε e]"
    s = A.state("s", True)
    G = A.dfa([(s, ea, s), (s, eb, s)], s, "G")
    automaton = mp.heap_automaton(model)
    assert mp.worst_case_heights(automaton, G, 4) == [0.0, 2.0, 4.0, 6.0, 8.0]
    assert mp.worst_case_growth_rate(automaton, G) == pytest.approx(2.0)
    assert mp.best_case_height(automaton, G, 6) == pytest.approx(6.0)
    matrix, index = mp.automaton_matrix(automaton, G)
    assert len(index) == 2


def test_minplus_duality(a):
    mm = mp.minplus_matrix([[1, None], [2, 0]])
    assert str(mm) == "[1 ε; 2 e]"
    assert str(mp.to_maxplus_matrix(mm)) == "[-1 ε; -2 e]"
    assert str(mp.to_minplus_matrix(a)) == "[-3 -7; -2 -4]"
    if mp.has_semiring_matrix():
        assert str(mp.semiring_matrix(a)) == "[3 7; 2 4]"
