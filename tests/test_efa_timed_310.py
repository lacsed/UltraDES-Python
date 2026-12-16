"""UltraDES 3.1.0 extended finite automata and timed DES."""
import ultrades.automata as A
import ultrades.efa as X
import ultrades.pipes as P
import ultrades.systems as S
import ultrades.timed as TM


def _buffer_system():
    s1, f1, s2, f2 = A.event("s1"), A.event("f1", False), A.event("s2"), A.event("f2", False)
    m1 = X.efa("M1", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(m1, "idle", s1, "busy")
    X.add_transition(m1, "busy", f1, "idle")
    m2 = X.efa("M2", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(m2, "idle", s2, "busy")
    X.add_transition(m2, "busy", f2, "idle")
    count = X.variable("count", 0, 2, 0, marked=[0])
    buf = X.efa("Buffer", ["b"], "b", ["b"])
    X.add_transition(buf, "b", f1, "b", count < 2, [count.increment()])
    X.add_transition(buf, "b", s2, "b", count > 0, [count.decrement()])
    return X.efa_system([m1, m2], [buf]), count, (s1, f1, s2, f2), m1


def test_expressions_render_like_csharp():
    count = X.variable("count", 0, 2, 0)
    assert str(count < 2) == "count < 2"
    assert str(~(count < 2)) == "not (count < 2)"
    assert str(count.eq(1)) == "count = 1"
    assert str(X.implies(count < 1, count < 2)) == "count < 1 => count < 2"
    assert str(X.if_then_else(count < 1, 1, 2)) == "(if count < 1 then 1 else 2)"
    assert str(X.min_(count, 1)) == "min(count, 1)"
    assert str((count + 1) * 2) == "(count + 1) * 2"
    assert str(X.boolean_variable("busy", False).describe()) == "busy in [0..1] = 0"


def test_symbolic_supervisor_guards():
    system, _, (s1, _, s2, _), _ = _buffer_system()
    plant, spec = X.flatten(system)
    assert plant.Size == 4 and spec.Size == 12
    assert X.flattened_supervisor(system).Size == 10
    sup = X.symbolic_supervisor(system)
    assert X.guards(sup) == {"s1": "count <= 1", "s2": "count >= 1"}
    assert X.guard(sup, s1) == "count <= 1"
    stats = X.supervisor_statistics(sup)
    assert stats["controlled_states"] == 10 and not stats["is_empty"]
    assert X.supervisor_to_automaton(sup).Size == 10
    assert X.state_space_size(system) == 12


def test_state_invariant_mutex():
    a, ra, b, rb = A.event("a"), A.event("ra", False), A.event("b"), A.event("rb", False)
    u1 = X.efa("U1", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(u1, "idle", a, "busy")
    X.add_transition(u1, "busy", ra, "idle")
    u2 = X.efa("U2", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(u2, "idle", b, "busy")
    X.add_transition(u2, "busy", rb, "idle")
    system = X.efa_system([u1, u2])
    X.add_state_invariant(system, "specification", ~(X.at(u1, "busy") & X.at(u2, "busy")))
    assert X.guards(X.symbolic_supervisor(system)) == {"a": "U2 = idle", "b": "U1 = idle"}


def test_efa_as_transition_system_and_pipes():
    system, _, (s1, f1, _, _), m1 = _buffer_system()
    ts = X.transition_system(system)
    assert "IDiscreteEventSystem" in S.interfaces(ts)
    assert len(S.reachable(ts)) == 12
    run = P.start(ts) | s1 | f1
    assert run.is_defined
    assert X.configuration_values(run.state)["values"] == {"count": 1}
    assert X.configuration_values(X.configuration(m1, "idle"))["locations"] == {"M1": "idle"}


def test_cif_export_and_import():
    import ultrades.cif as cif
    from _models import SMALL_CIF

    system, _, _, _ = _buffer_system()
    assert X.to_cif(system) is not None
    assert X.from_cif(cif.parse_cif(SMALL_CIF)).Plants.Count == 1


def test_discrete_clock():
    clock = X.discrete_clock("c", 3)
    start, done = A.event("start"), A.event("done", False)
    machine = X.efa("M", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(machine, "idle", start, "busy", None, [clock.Reset()])
    X.add_transition(machine, "busy", done, "idle", X.Expr(clock.AtLeast(2)))
    X.add_transition(machine, "idle", X.DEFAULT_TICK, "idle")
    X.add_tick_self_loops(clock, machine, ["busy"])
    assert X.flatten(machine).Size == 7


def test_activity_and_timed_transition_graphs():
    alpha, beta = A.event("alpha"), A.event("beta")
    atg = TM.activity_transition_graph("G", ["0"], "0", ["0"])
    TM.add_transition(atg, "0", alpha, "0", 1, 1)
    TM.add_transition(atg, "0", beta, "0", 2, 3)
    ttg = TM.to_timed_transition_graph(atg)
    assert ttg.Size == 8
    assert TM.is_activity_loop_free(ttg)
    assert TM.time_bounds(atg, beta) == (2, 3)
    run = P.start(ttg)
    assert TM.tick(run).is_defined
    assert not TM.ticks(run, 2).is_defined  # alpha's deadline forbids the second tick


def test_timed_supervisory_control():
    j, p = A.event("j"), A.event("p", False)
    car = TM.activity_transition_graph("CAR", ["a", "g"], "a", ["g"])
    TM.add_transition(car, "a", p, "g", 2, 2)
    ped = TM.activity_transition_graph("PED", ["r", "c"], "r", ["c"])
    TM.add_transition(ped, "r", j, "c", 1, None)
    car_t, ped_t = TM.to_timed_transition_graph(car), TM.to_timed_transition_graph(ped)
    plant = A.parallel_composition(car_t, ped_t)
    tick = TM.DEFAULT_TICK
    q0, q1 = A.state("s0", True), A.state("s1", True)
    spec = A.dfa([(q0, tick, q0), (q0, j, q1), (q1, tick, q1), (q1, p, q1)], q0, "JumpFirst")
    sup = TM.supremal_controllable_sublanguage(plant, spec, [j])
    assert sup.Size == 5
    assert TM.is_controllable(plant, sup, [j])
    assert len(TM.tick_preemptions(plant, sup, [j])) == 1
    assert TM.supremal_controllable_sublanguage(plant, spec, []).Size == 0
    assert TM.monolithic_supervisor([car_t, ped_t], [spec], [j]).Size == 5
