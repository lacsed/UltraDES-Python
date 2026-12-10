"""Compositional and symbolic synthesis wrappers (UltraDES 3.0.0)."""
import pytest

from ultrades import automata as ua
from ultrades import symbolic

from _models import transfer_line


def _closed_loop(supervisors, plants):
    return ua.minimize(ua.trim(ua.parallel_composition(list(supervisors) + list(plants))))


def test_compositional_modular_matches_monolithic_behavior():
    plants, specs = transfer_line()
    monolithic = ua.monolithic_supervisor(plants, specs)
    supervisors, stats = ua.compositional_modular_supervisors(plants, specs, return_statistics=True)
    assert supervisors and all(isinstance(s, ua.DeterministicFiniteAutomaton) for s in supervisors)
    assert ua.isomorphism(_closed_loop(supervisors, plants), ua.minimize(monolithic))
    assert stats["initial_modules"] == len(specs)
    assert stats["final_modules"] == len(supervisors)
    assert set(stats) >= {"merges", "conflict_checks", "total_supervisor_states"}


def test_compositional_modular_without_statistics_returns_list():
    plants, specs = transfer_line()
    assert isinstance(ua.compositional_modular_supervisors(plants, specs), list)


def test_is_conflicting_compositional():
    plants, specs = transfer_line()
    modular = ua.local_modular_supervisors(plants, specs)
    assert ua.is_conflicting_compositional(modular + plants) is False
    conflicting, largest = ua.is_conflicting_compositional(modular + plants, return_largest_intermediate=True)
    assert conflicting is False and largest >= 1


def test_is_conflicting_compositional_detects_blocking():
    p, q = ua.state("p", True), ua.state("q")
    x, y = ua.event("x"), ua.event("y")
    g1 = ua.dfa([(p, x, q), (q, y, p)], p, "G1")
    r0, r1 = ua.state("r0"), ua.state("r1", True)
    g2 = ua.dfa([(r0, y, r1)], r0, "G2")
    assert ua.is_conflicting_compositional([g1, g2]) is True


@pytest.mark.parametrize("algorithm", symbolic.REACHABILITY_ALGORITHMS)
@pytest.mark.parametrize("order", ["Natural", "sloan", "reverse_weighted_cuthill_mckee", "DCSH"])
def test_symbolic_monolithic_matches_explicit(algorithm, order):
    plants, specs = transfer_line()
    explicit = ua.monolithic_supervisor(plants, specs)
    sup = symbolic.monolithic_supervisor(plants, specs, reachability_algorithm=algorithm, variable_order=order)
    assert symbolic.reachable_state_count(sup) == len(ua.states(explicit))
    assert not symbolic.is_empty(sup)
    assert ua.isomorphism(ua.minimize(symbolic.to_automaton(sup)), ua.minimize(explicit))


def test_symbolic_supervisor_queries():
    plants, specs = transfer_line()
    sup = symbolic.monolithic_supervisor(plants, specs)
    assert [a.ToString() for a in symbolic.component_automata(sup)] == ["M1", "M2", "M3", "B1", "B2"]
    x0 = symbolic.initial_state(sup)
    assert [str(q) for q in x0] == ["I1", "I2", "I3", "E0", "E1"]
    assert symbolic.is_allowed(sup, x0) and symbolic.is_reachable(sup, x0)
    assert [str(e) for e in symbolic.enabled_events(sup, x0)] == ["a1"]
    assert symbolic.is_enabled(sup, x0, "a1") and not symbolic.is_enabled(sup, x0, "a2")
    assert symbolic.step(sup, x0, "a2") is None
    nxt = symbolic.step(sup, x0, "a1")
    assert [str(q) for q in nxt] == ["W1", "I2", "I3", "E0", "E1"]
    # Names work as well as state objects.
    assert symbolic.is_allowed(sup, ["W1", "I2", "I3", "E0", "E1"])
    # M1 working with B1 full could overflow B1 through the uncontrollable b1.
    assert not symbolic.is_allowed(sup, ["W1", "I2", "I3", "F0", "E1"])
    assert not symbolic.is_reachable(sup, ["W1", "I2", "I3", "F0", "E1"])
    with pytest.raises(ValueError):
        symbolic.is_allowed(sup, x0[:2])


def test_symbolic_statistics_dictionary():
    plants, specs = transfer_line()
    sup = symbolic.monolithic_supervisor(plants, specs, variable_order="Sloan")
    stats = symbolic.statistics(sup)
    assert stats["variable_order_used"] == "Sloan"
    assert stats["reachability_algorithm"] == "Chaining"
    assert stats["reachable_states"] == symbolic.reachable_state_count(sup)
    assert stats["bdd_variables"] > 0 and stats["weighted_event_span"] >= 0
    assert sorted(stats["automaton_order"]) == ["B1", "B2", "M1", "M2", "M3"]


def test_synthesis_options_round_trip_and_validation():
    options = symbolic.synthesis_options(
        variable_order="reverse_sloan",
        edge_order="sorted",
        reachability_algorithm="saturation",
        state_exclusion_application="naive",
        non_blocking=False,
        compute_reachable_states=False,
        random_seed=7,
        cache_size=1024,
    )
    assert str(options.VariableOrder) == "ReverseSloan"
    assert str(options.EdgeOrder) == "Sorted"
    assert str(options.ReachabilityAlgorithm) == "Saturation"
    assert str(options.StateExclusionApplication) == "Naive"
    assert options.NonBlocking is False and options.ComputeReachableStates is False
    assert options.RandomSeed == 7 and options.CacheSize == 1024
    copy = symbolic.synthesis_options(options, random_seed=9)
    assert copy.RandomSeed == 9 and str(copy.VariableOrder) == "ReverseSloan"
    assert options.RandomSeed == 7
    defaults = symbolic.synthesis_options()
    assert str(defaults.VariableOrder) == "Dcsh" and defaults.ComputeReachableStates is True
    with pytest.raises(ValueError):
        symbolic.synthesis_options(variable_order="nope")
    with pytest.raises(TypeError):
        symbolic.synthesis_options(not_an_option=1)


def test_state_exclusion_restricts_behavior():
    plants, specs = transfer_line()
    m1, m2 = plants[0], plants[1]
    base = symbolic.reachable_state_count(symbolic.monolithic_supervisor(plants, specs))
    restricted = symbolic.monolithic_supervisor(
        plants, specs, state_exclusions=[symbolic.state_exclusion((m1, "W1"), (m2, "W2"))]
    )
    assert 0 < symbolic.reachable_state_count(restricted) < base
    for x in [("W1", "W2", "I3", "E0", "E1"), ("W1", "W2", "W3", "E0", "E1")]:
        assert not symbolic.is_reachable(restricted, x)
    with pytest.raises(ValueError):
        symbolic.state_exclusion()


def test_symbolic_compositional_modular_and_conflict_check():
    plants, specs = transfer_line()
    explicit = ua.monolithic_supervisor(plants, specs)
    supervisors, stats = symbolic.compositional_modular_supervisors(plants, specs, return_statistics=True)
    assert supervisors and stats["final_modules"] == len(supervisors)
    assert symbolic.is_conflicting(supervisors) is False
    conflicting, reachable = symbolic.is_conflicting(supervisors, return_reachable_states=True)
    assert conflicting is False and reachable == len(ua.states(explicit))
