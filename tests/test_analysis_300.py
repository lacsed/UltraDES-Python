"""Opacity with initial states, detectability and bisimulation (UltraDES 3.0.0)."""
import pytest

from ultrades import automata as ua
from ultrades import bisimulation, detectability, opacity

from _models import partially_observed, transfer_line


def test_existing_opacity_wrappers_work_with_3_0_0():
    g, u = partially_observed()
    is_opaque, estimator = ua.current_step_opacity(g, [u], ["s2"])
    assert is_opaque is True and estimator is not None
    assert ua.initial_state_opacity(g, [u], ["s2"])[0] is True
    assert ua.k_steps_opacity(g, [u], ["s2"], 1)[0] is True
    assert ua.initial_final_state_opacity(g, [u], [("s0", "s1")])[0] is False


def test_opacity_initial_states_default_matches_legacy_module():
    g, u = partially_observed()
    assert opacity.current_state_opacity(g, [u], ["s2"])[0] == ua.current_step_opacity(g, [u], ["s2"])[0]
    assert opacity.initial_state_opacity(g, [u], ["s2"])[0] == ua.initial_state_opacity(g, [u], ["s2"])[0]
    assert opacity.k_step_opacity(g, ["u"], ["s2"], 2)[0] == ua.k_steps_opacity(g, [u], ["s2"], 2)[0]


def test_opacity_with_explicit_initial_states():
    g, u = partially_observed()
    # With X0 = {s2} the intruder knows the system starts in the secret state s2.
    assert opacity.initial_state_opacity(g, [u], ["s2"], initial_states=["s2"])[0] is False
    # With X0 = all states, s0 and s2 are indistinguishable initially.
    assert opacity.initial_state_opacity(g, [u], ["s2"], initial_states="all")[0] is True
    # (s0, s1) is revealed when s0 is the only start, hidden by (s2, s1) when all starts are possible.
    assert opacity.initial_final_state_opacity(g, [u], [("s0", "s1")])[0] is False
    assert opacity.initial_final_state_opacity(g, [u], [("s0", "s1")], initial_states="all")[0] is True
    assert opacity.current_state_opacity(g, [u], ["s1"], initial_states=["s0"])[0] is False
    with pytest.raises(ValueError):
        opacity.current_state_opacity(g, [u], ["s1"], initial_states=["missing"])


def test_detectability_properties_and_detector():
    g, u = partially_observed()
    assert detectability.is_strongly_detectable(g, [u]) is False
    assert detectability.is_weakly_detectable(g, [u]) is False
    assert detectability.is_strongly_periodically_detectable(g, [u]) is True
    assert detectability.is_weakly_periodically_detectable(g, [u]) is True
    detector = detectability.create_detector(g, [u])
    assert len(ua.states(detector)) >= 2
    all_states = detectability.create_detector(g, [u], initial_states="all")
    assert len(ua.states(all_states)) >= len(ua.states(detector))


def test_detectability_fully_observed_is_strong():
    g, _ = partially_observed()
    assert detectability.is_strongly_detectable(g, []) is True
    assert detectability.is_strongly_detectable(g, [], initial_states=["s0"]) is True


def test_bisimulation_partition_and_quotient():
    plants, specs = transfer_line()
    sup = ua.monolithic_supervisor(plants, specs)
    assert bisimulation.is_bisimilar(sup, ua.minimize(sup)) is True
    partition = bisimulation.bisimulation_partition(sup)
    assert sum(len(block) for block in partition) == len(ua.states(sup))
    assert all(isinstance(q, ua.PythonState) for block in partition for q in block)
    quotient = bisimulation.bisimulation_quotient(sup)
    assert len(ua.states(quotient)) == len(partition)
    assert ua.isomorphism(ua.minimize(quotient), ua.minimize(sup))


def test_bisimulation_distinguishes_marking():
    p, q = ua.state("p", True), ua.state("q")
    x = ua.event("x")
    g1 = ua.dfa([(p, x, p)], p, "G1")
    g2 = ua.dfa([(q, x, q)], q, "G2")
    assert bisimulation.is_bisimilar(g1, g2) is False


def test_observation_equivalence():
    g, u = partially_observed()
    assert bisimulation.is_observationally_equivalent(g, g, ["u"]) is True
    partition = bisimulation.observation_equivalence_partition(g, [u])
    assert sum(len(block) for block in partition) == 3
    quotient = bisimulation.observation_equivalence_quotient(g, ["u"])
    assert 1 <= len(ua.states(quotient)) <= 3
