"""UltraDES 3.1.0 conversions between automata, regular expressions, Petri nets and EFAs."""
import ultrades.automata as A
import ultrades.conversions as C
import ultrades.petrinets as pn


def _g():
    s0, s1 = A.state("i", True), A.state("w")
    a, b = A.event("a"), A.event("b", False)
    return A.dfa([(s0, a, s1), (s1, b, s0)], s0, "G")


def test_dfa_nfa_round_trip():
    G = _g()
    nfa = C.dfa_to_nfa(G)
    assert C.nfa_to_dfa(nfa).Size == 2
    assert C.to_dfa(nfa).Size == 2
    assert C.to_nfa(G) is not None


def test_regular_expressions():
    G = _g()
    regex = C.regex_from_dfa(G)
    assert str(regex)
    assert A.minimize(C.regex_to_dfa(regex)).Size == 2


def test_dfa_to_petri_net_and_back():
    G = _g()
    net = C.dfa_to_petri_net(G)
    assert net is not None
    net, m0 = _buffer()
    silent = C.petri_net_to_labeled(net, m0)
    assert C.to_dfa(silent).Size == 1  # every transition is silent without event_of
    labelled = C.petri_net_to_labeled(net, m0, {"put": A.event("put"), "get": A.event("get", False)})
    assert C.to_dfa(labelled).Size == 2


def _buffer():
    net = pn.build("buffer", [("empty", "put"), ("put", "full"), ("full", "get"), ("get", "empty")], places=["empty", "full"])
    return net, {"empty": 1}


def test_dfa_to_efa():
    G = _g()
    assert C.dfa_to_efa(G) is not None
    assert C.dfa_to_efa_system(G) is not None
    assert C.efa_system_from_automata([G], []) is not None


def test_teg_conversions():
    teg = pn.teg_from_arcs([("t1", "t2", 3.0, 0), ("t2", "t1", 1.0, 1)])
    net, marking = C.teg_to_petri_net(teg)
    back = C.teg_from_petri_net(net, marking, {p: teg.HoldingTime(p) for p in teg.Places})
    assert len(pn.teg_arcs(back)) == 2
