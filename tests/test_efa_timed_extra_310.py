"""Comprehensive tests for ultrades.efa and ultrades.timed (UltraDES 3.1.0).

Ports every EFA and timed-DES example from the UltraDES 3.1.0 wiki
(EFA-and-timed-DES.md, Model-conversions.md, Pipe-operators-and-common-interfaces.md)
and /workspace/ultrades-wiki/examples/Program.cs, and exercises every public
wrapper in ultrades.efa and ultrades.timed.
"""
import inspect
import pytest

import ultrades.automata as A
import ultrades.cif as CIF
import ultrades.conversions as C
import ultrades.efa as X
import ultrades.pipes as P
import ultrades.symbolic as SYM
import ultrades.systems as S
import ultrades.timed as TM


def _wiki_buffer_system():
    """Wiki EFA-and-timed-DES.md example: M1, M2 and capacity-2 Buffer with counter."""
    s1 = A.event("s1", True)
    f1 = A.event("f1", False)
    s2 = A.event("s2", True)
    f2 = A.event("f2", False)

    m1 = X.efa("M1", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(m1, "idle", s1, "busy")
    X.add_transition(m1, "busy", f1, "idle")

    m2 = X.efa("M2", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(m2, "idle", s2, "busy")
    X.add_transition(m2, "busy", f2, "idle")

    count = X.variable("count", 0, 2, initial=0, marked=[0])
    buf = X.efa("Buffer", ["b"], "b", ["b"])
    X.add_transition(buf, "b", f1, "b", count < 2, [count.increment()])
    X.add_transition(buf, "b", s2, "b", count > 0, [count.decrement()])

    system = X.efa_system()
    X.add_plant(system, m1)
    X.add_plant(system, m2)
    X.add_specification(system, buf)
    return system, (m1, m2, buf), count, (s1, f1, s2, f2)


# ---------------------------------------------------------------------------
# Wiki Example 1: Buffer with counter and both synthesis routes
# ---------------------------------------------------------------------------
def test_wiki_buffer_both_synthesis_routes_and_guards():
    system, (m1, m2, buf), count, (s1, f1, s2, f2) = _wiki_buffer_system()

    # Validate and inspect system
    X.validate(system)
    assert X.state_space_size(system) == 12
    assert X.role_of(system, count) == "Specification"
    assert X.variables(system) == [count]
    assert {str(e) for e in X.events(system)} == {"s1", "f1", "s2", "f2"}

    # Route 1: explicit flattening + MonolithicSupervisor
    flat_plant, flat_spec = X.flatten(system)
    flat_sup = X.flattened_supervisor(system)
    assert flat_plant.Size == 4
    assert flat_spec.Size == 12
    assert flat_sup.Size == 10
    # Nonblocking=False also supported
    flat_sup_nb_false = X.flattened_supervisor(system, nonblocking=False)
    assert flat_sup_nb_false.Size >= flat_sup.Size

    # Route 2: symbolic BDD synthesis + readable guards
    sym_sup = X.symbolic_supervisor(system)
    stats = X.supervisor_statistics(sym_sup)
    assert stats["reachable_states"] == flat_sup.Size == 10
    assert stats["controlled_states"] == 10
    assert stats["is_empty"] is False

    # Detailed BDD statistics and underlying CIF supervisor
    bdd_stats = X.synthesis_statistics(sym_sup)
    assert bdd_stats["reachable_states"] == 10
    assert bdd_stats["bdd_variables"] > 0
    cif_sup = X.cif_supervisor(sym_sup)
    assert CIF.reachable_state_count(cif_sup) == 10

    # Controllable events and guard objects
    assert {str(e) for e in X.controllable_events(sym_sup)} == {"s1", "s2"}
    g1 = X.get_guard(sym_sup, s1)
    g2 = X.get_guard(sym_sup, s2)
    assert str(g1) == "s1: [count <= 1]"
    assert str(X.guard_expression(g1)) == "count <= 1"
    assert X.guard(sym_sup, s1) == "count <= 1"
    assert X.guard(sym_sup, "s1") == "count <= 1"
    assert str(g2) == "s2: [count >= 1]"
    assert str(X.guard_expression(g2)) == "count >= 1"
    assert X.guards(sym_sup) == {"s1": "count <= 1", "s2": "count >= 1"}
    objs = X.guard_objects(sym_sup)
    assert set(objs.keys()) == {"s1", "s2"}
    assert str(objs["s1"]) == "s1: [count <= 1]"

    assert not X.guard_is_always_true(g1)
    assert not X.guard_is_always_false(g1)
    assert X.allowed_state_count(g1) == 4
    assert X.forbidden_state_count(g1) == 2

    # Wiki: count=2 in every forbidden state of g1
    forb = X.forbidden_states(g1)
    assert len(forb) == 2
    for st in forb:
        assert X.configuration_value(st, count) == 2
        assert X.configuration_value(st, "count") == 2
        assert X.evaluate(count, st) == 2
        assert X.evaluate(X.guard_expression(g1), st) is False
        assert X.guard_holds(g1, st) is False

    allowed = X.allowed_states(g1)
    assert len(allowed) == 4
    for st in allowed:
        assert X.evaluate(count, st) <= 1
        assert X.evaluate(X.guard_expression(g1), st) is True
        assert X.guard_holds(g1, st) is True

    # InitialState, IsAllowed, IsReachable, IsEnabled
    init = X.initial_state(sym_sup)
    assert X.state_values(init) == {
        "locations": {"M1": "idle", "M2": "idle", "Buffer": "b"},
        "values": {"count": 0},
    }
    assert X.is_allowed(sym_sup, init) is True
    assert X.is_reachable(sym_sup, init) is True
    assert X.is_enabled(sym_sup, init, s1) is True
    assert X.is_enabled(sym_sup, init, "s1") is True
    assert X.is_enabled(sym_sup, init, s2) is False
    assert X.is_enabled(sym_sup, init, "s2") is False

    # Bad state: M1 busy while count == 2 (uncontrollable f1 would overflow buffer)
    bad = X.efa_state({m1: "busy", m2: "idle", buf: "b"}, {count: 2})
    assert X.is_allowed(sym_sup, bad) is False
    assert X.is_reachable(sym_sup, bad) is False
    assert X.is_enabled(sym_sup, bad, f1) is False

    # Explicit expansion matches flattened supervisor
    exp_sup = X.supervisor_to_automaton(sym_sup)
    assert exp_sup.Size == flat_sup.Size == 10
    assert A.isomorphism(exp_sup, flat_sup)

    # Custom SymbolicSynthesisOptions passed to symbolic_supervisor
    opts = SYM.synthesis_options(variable_order="Sloan", reachability_algorithm="Saturation")
    sym_sup_opt = X.symbolic_supervisor(system, options=opts)
    assert X.supervisor_statistics(sym_sup_opt)["reachable_states"] == 10
    assert X.guards(sym_sup_opt) == {"s1": "count <= 1", "s2": "count >= 1"}


# ---------------------------------------------------------------------------
# Wiki Example 2: Mutual exclusion with state invariant and location guards
# ---------------------------------------------------------------------------
def test_wiki_mutex_state_invariant_and_location_guards():
    a = A.event("a", True)
    ra = A.event("ra", False)
    b = A.event("b", True)
    rb = A.event("rb", False)

    u1 = X.efa("U1", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(u1, "idle", a, "busy")
    X.add_transition(u1, "busy", ra, "idle")

    u2 = X.efa("U2", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(u2, "idle", b, "busy")
    X.add_transition(u2, "busy", rb, "idle")

    mutex = X.efa_system([u1, u2])
    inv = ~(X.at(u1, "busy") & X.at(u2, "busy"))
    X.add_state_invariant(mutex, "specification", inv)

    assert X.referenced_automata(inv) == [u1, u2]
    assert X.referenced_variables(inv) == []

    sup = X.symbolic_supervisor(mutex)
    assert str(X.guard_expression(X.get_guard(sup, a))) == "U2 = idle"
    assert str(X.guard_expression(X.get_guard(sup, b))) == "U1 = idle"
    assert X.flattened_supervisor(mutex).Size == 3
    assert X.supervisor_to_automaton(sup).Size == 3


# ---------------------------------------------------------------------------
# Wiki Example 3: CIF bridge (ToCifModel and FromCifModel)
# ---------------------------------------------------------------------------
def test_wiki_cif_bridge_roundtrip_and_marking_conditions(tmp_path):
    system, _, _, _ = _wiki_buffer_system()

    # Wiki lines 116-117: EfaSystem -> CifModel -> CifSynthesis
    cif_model = X.to_cif(system)
    cif_sup = CIF.synthesize(cif_model)
    assert CIF.reachable_state_count(cif_sup) == 10

    # Wiki lines 119-121: CifImporter.FromFile -> EfaSystem.FromCifModel -> FlattenedMonolithicSupervisor
    # Includes plant, requirement, discrete variable, state invariant, and non-location marked predicate.
    cif_text = """
    controllable inc, dec;
    plant Counter:
      disc int[0..3] x = 0;
      marked x <= 1;
      location l0:
        initial;
        marked;
        edge inc when x < 3 do x := x + 1;
        edge dec when x > 0 do x := x - 1;
    end
    requirement invariant Counter.x <= 2;
    """
    cif_file = tmp_path / "counter.cif"
    cif_file.write_text(cif_text, encoding="utf-8")
    imported = CIF.read_cif(cif_file)
    efa_sys = X.from_cif(imported)
    assert len(list(efa_sys.Plants)) == 1
    assert len(X.variables(efa_sys)) == 1
    assert len(list(efa_sys.StateInvariants)) >= 1
    assert len(list(efa_sys.MarkingConditions)) >= 1
    assert X.flattened_supervisor(efa_sys).Size == 3
    assert X.supervisor_statistics(X.symbolic_supervisor(efa_sys))["reachable_states"] == 3
    assert CIF.reachable_state_count(CIF.synthesize(imported)) == 3

    # Variable-free EFA system round-trips through ToCifModel -> FromCifModel
    a = A.event("a", True)
    b = A.event("b", False)
    m = X.efa("M", ["i", "w"], "i", ["i"])
    X.add_transition(m, "i", a, "w")
    X.add_transition(m, "w", b, "i")
    roundtrip = X.from_cif(X.to_cif(X.efa_system([m])))
    assert len(list(roundtrip.Plants)) == 1
    assert X.flatten(roundtrip)[0].Size == 2

    # Wiki Limitations: FromCifModel rejects models with monitored events or additional initial predicates
    monitored_cif = CIF.parse_cif("""
    controllable e;
    plant P:
      monitor e;
      location l0: initial; marked;
    end
    """)
    with pytest.raises(Exception):
        X.from_cif(monitored_cif)


# ---------------------------------------------------------------------------
# Wiki Example 4: DiscreteClock (deadline + saturating + TDES composition)
# ---------------------------------------------------------------------------
def test_wiki_discrete_clock_deadline_and_saturating():
    # DefaultTick identity across DiscreteClock, TdesSupervisoryControl, TimedRun
    assert X.DEFAULT_TICK == TM.DEFAULT_TICK
    assert str(X.DEFAULT_TICK) == "tick"
    assert not X.DEFAULT_TICK.controllable

    tick = X.DEFAULT_TICK
    start = A.event("start", True)
    done = A.event("done", False)

    clock = X.discrete_clock("c", 3)
    c_var = X.clock_variable(clock)
    assert c_var.name == "c"
    assert c_var.lower == 0 and c_var.upper == 3 and c_var.domain_size == 4

    machine = X.efa("M", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(machine, "idle", start, "busy", None, [X.clock_reset(clock)])
    X.add_transition(machine, "busy", done, "idle", X.clock_at_least(clock, 2))
    X.add_transition(machine, "idle", tick, "idle")
    X.add_tick_self_loops(clock, machine, ["busy"], tick=tick)

    # Wiki: once started, "done" requires at least 2 ticks and cannot be delayed past 3 ticks.
    dfa = X.flatten(machine)
    assert dfa.Size == 7
    assert TM.is_activity_loop_free(dfa)

    # 0 or 1 ticks after start -> done not enabled
    assert not (P.start(dfa) | start | done).is_defined
    assert not (P.start(dfa) | start | tick | done).is_defined
    # 2 or 3 ticks after start -> done enabled and returns to marked state
    r2 = P.start(dfa) | start | tick | tick | done
    assert r2.is_defined and r2.is_marked
    r3 = P.start(dfa) | start | tick | tick | tick | done
    assert r3.is_defined and r3.is_marked
    # 4th tick while busy is blocked by the deadline (max = 3)
    assert not (P.start(dfa) | start | tick | tick | tick | tick).is_defined

    # Test clock_at_most, clock_advance (regular and saturating), and saturating tick self-loops
    assert str(X.clock_at_most(clock, 2)) == "c <= 2"
    assert "c + 1" in str(X.clock_advance(clock, saturating=False))
    assert "min(" in str(X.clock_advance(clock, saturating=True))

    clock_sat = X.discrete_clock("cs", 2)
    m_sat = X.efa("MSat", ["run"], "run", ["run"])
    X.add_transition(m_sat, "run", done, "run", X.clock_at_least(clock_sat, 1) & X.clock_at_most(clock_sat, 2), [X.clock_reset(clock_sat)])
    X.add_tick_self_loops(clock_sat, m_sat, ["run"], tick=tick, saturating=True)
    dfa_sat = X.flatten(m_sat)
    # Saturating clock never blocks tick: 5 consecutive ticks succeed and remain defined
    r_sat = TM.ticks(P.start(dfa_sat), 5)
    assert r_sat.is_defined
    assert (r_sat | done).is_defined

    # Flattened clocked EFA can be supervised with TdesSupervisoryControl (forcible event)
    # Force "done" before tick 3 is reached by specifying at most 2 ticks in busy
    q0 = A.state("q0", True)
    q1 = A.state("q1", False)
    q2 = A.state("q2", False)
    q3 = A.state("q3", False)
    spec_fast = A.dfa(
        [
            (q0, tick, q0),
            (q0, start, q1),
            (q1, tick, q2),
            (q2, tick, q3),
            (q3, done, q0),
        ],
        q0,
        "DoneAt2",
    )
    sup_tdes = TM.supremal_controllable_sublanguage(dfa, spec_fast, [done])
    assert sup_tdes.Size > 0
    assert TM.is_controllable(dfa, sup_tdes, [done])
    preempts = TM.tick_preemptions(dfa, sup_tdes, [done])
    assert len(preempts) == 1 and done in preempts[0][2]


# ---------------------------------------------------------------------------
# Wiki Example 5: ActivityTransitionGraph and TimedTransitionGraph
# ---------------------------------------------------------------------------
def test_wiki_activity_and_timed_transition_graph():
    alpha = A.event("alpha", True)
    beta = A.event("beta", True)

    atg = TM.activity_transition_graph("G", ["0"], "0", ["0"])
    TM.add_transition(atg, "0", alpha, "0", lower=1, upper=1)
    TM.add_transition(atg, "0", beta, "0", lower=2, upper=3)

    # ATG inspection helpers
    assert TM.activities(atg) == ["0"]
    assert TM.initial_activity(atg) == "0"
    assert TM.marked_activities(atg) == ["0"]
    assert TM.events(atg) == [alpha, beta]
    assert TM.transitions(atg) == [("0", alpha, "0"), ("0", beta, "0")]
    assert TM.time_bounds(atg, alpha) == (1, 1)
    assert TM.time_bounds(atg, beta) == (2, 3)

    ttg = TM.to_timed_transition_graph(atg)

    # Exact wiki results
    assert ttg.Size == 8
    assert str(ttg.InitialState) == "0[alpha=1,beta=3]"
    assert TM.is_activity_loop_free(ttg) is True

    # TimedRun: tick, ticks, step_ticks (lenient and strict)
    r0 = P.start(ttg)
    r1 = TM.tick(r0)
    assert r1.is_defined
    assert str(r1.state) == "0[alpha=0,beta=2]"
    # Strict step_ticks by 0 is a no-op, by 1 succeeds, by 2 raises UndefinedTransitionException
    assert TM.step_ticks(r0, 0).state == r0.state
    assert TM.step_ticks(r0, 1).state == r1.state
    with pytest.raises(P.UndefinedTransitionException):
        TM.step_ticks(r0, 2)
    # Lenient ticks(2) stops stuck on tick
    stuck = TM.ticks(r0, 2)
    assert not stuck.is_defined and stuck.failed_label == TM.DEFAULT_TICK
    # After 1 tick, alpha can happen, resetting alpha's timer to 1 and preserving beta=2
    after_alpha = r1 >> alpha
    assert str(after_alpha.state) == "0[alpha=1,beta=2]"
    # Raw C# Run also works with TimedRun wrappers
    raw_run = TM.tick(ttg.Start())
    assert raw_run.IsDefined and str(raw_run.State) == "0[alpha=0,beta=2]"

    # Separate set_time_bounds after un-bounded add_transition
    atg2 = TM.activity_transition_graph("G2", ["0"], "0", ["0"])
    TM.add_transition(atg2, "0", alpha, "0")
    TM.set_time_bounds(atg2, alpha, 0, None)
    assert TM.time_bounds(atg2, alpha) == (0, None)
    ttg_loop = TM.to_timed_transition_graph(atg2)
    # Lower bound 0 on a self-loop creates an activity loop without tick
    assert TM.is_activity_loop_free(ttg_loop) is False


# ---------------------------------------------------------------------------
# Wiki Example 6: Endangered pedestrian with a forcible event
# ---------------------------------------------------------------------------
def test_wiki_endangered_pedestrian_tdes_supervisory_control():
    tick = TM.DEFAULT_TICK
    j = A.event("j", True)    # pedestrian jumps (forcible)
    p = A.event("p", False)   # car passes

    car_atg = TM.activity_transition_graph("CAR", ["a", "g"], "a", ["g"])
    TM.add_transition(car_atg, "a", p, "g", lower=2, upper=2)
    car = TM.to_timed_transition_graph(car_atg)

    ped_atg = TM.activity_transition_graph("PED", ["r", "c"], "r", ["c"])
    TM.add_transition(ped_atg, "r", j, "c", lower=1, upper=None)
    ped = TM.to_timed_transition_graph(ped_atg)
    assert TM.time_bounds(ped_atg, j) == (1, None)

    plant = A.parallel_composition(car, ped)
    assert TM.is_activity_loop_free(plant)

    s0 = A.state("s0", True)
    s1 = A.state("s1", True)
    spec = A.dfa(
        [
            (s0, tick, s0),
            (s0, j, s1),
            (s1, tick, s1),
            (s1, p, s1),
        ],
        s0,
        "JumpFirst",
    )

    sup = TM.supremal_controllable_sublanguage(plant, spec, [j])
    sup_mono = TM.monolithic_supervisor([car, ped], [spec], [j])
    assert sup.Size == 5
    assert sup_mono.Size == 5
    assert A.isomorphism(sup, sup_mono)

    # Wiki: IsControllable == True; TickPreemptions.Count == 1; ForcedEvents contains j
    assert TM.is_controllable(plant, sup, [j]) is True
    assert TM.controllability_violations(plant, sup, [j]) == []

    preemptions = TM.tick_preemptions(plant, sup, [j])
    assert len(preemptions) == 1
    plant_st, sup_st, forced = preemptions[0]
    assert plant_st is not None and sup_st is not None
    assert j in forced

    # Wiki: Without forcible events, sup is invalid (tick illegally disabled) and synthesis is empty
    assert TM.is_controllable(plant, sup, []) is False
    violations = TM.controllability_violations(plant, sup, [])
    assert len(violations) >= 1
    assert any(ev == tick for _, _, ev in violations)

    empty_sup = TM.supremal_controllable_sublanguage(plant, spec, [])
    assert empty_sup.Size == 0

    # Custom tick event works end-to-end
    clk = A.event("clk", False)
    car_clk = TM.to_timed_transition_graph(car_atg, tick=clk)
    ped_clk = TM.to_timed_transition_graph(ped_atg, tick=clk)
    spec_clk = A.dfa(
        [(s0, clk, s0), (s0, j, s1), (s1, clk, s1), (s1, p, s1)],
        s0,
        "JumpFirstClk",
    )
    sup_clk = TM.monolithic_supervisor([car_clk, ped_clk], [spec_clk], [j], tick=clk)
    assert sup_clk.Size == 5
    assert TM.is_controllable(A.parallel_composition(car_clk, ped_clk), sup_clk, [j], tick=clk)
    assert TM.tick(P.start(sup_clk), tick_event=clk).is_defined
    assert TM.step_ticks(P.start(sup_clk), 1, tick_event=clk).is_defined

    # Forcible uncontrollable event: forcibility is independent of controllability
    ju = A.event("ju", False)
    ped_u = TM.to_timed_transition_graph(
        TM.add_transition(TM.activity_transition_graph("PEDu", ["r", "c"], "r", ["c"]), "r", ju, "c", 1, None)
    )
    spec_u = A.dfa([(s0, tick, s0), (s0, ju, s1), (s1, tick, s1), (s1, p, s1)], s0, "JumpFirstU")
    sup_u = TM.monolithic_supervisor([car, ped_u], [spec_u], [ju])
    assert sup_u.Size == 5
    assert TM.is_controllable(A.parallel_composition(car, ped_u), sup_u, [ju])


# ---------------------------------------------------------------------------
# Program.cs Example: Conversions() — EfaSystem.FromAutomata
# ---------------------------------------------------------------------------
def test_program_cs_dfa_to_efa_system_and_synthesis():
    i = A.state("i", True)
    w = A.state("w", False)
    a = A.event("a", True)
    b = A.event("b", False)
    c = A.event("c", True)
    plant = A.dfa([(i, a, w), (w, b, i), (i, c, i)], i, "G")

    s0 = A.state("s0", True)
    s1 = A.state("s1", True)
    spec = A.dfa([(s0, a, s1), (s1, c, s0), (s1, b, s1)], s0, "E")

    # EfaSystem.FromAutomata (Program.cs line 303-311)
    system = X.from_automata([plant], [spec])
    sup_efa = X.flattened_supervisor(system)
    sup_dfa = A.monolithic_supervisor([plant], [spec])
    assert sup_efa.Size == sup_dfa.Size
    assert A.isomorphism(sup_efa, sup_dfa)

    # Symbolic route also matches
    sym_sup = X.symbolic_supervisor(system)
    assert X.supervisor_statistics(sym_sup)["reachable_states"] == sup_dfa.Size
    assert X.supervisor_to_automaton(sym_sup).Size == sup_dfa.Size

    # Single DFA -> EFA conversion in efa.py and conversions.py
    efa_g = X.from_automaton(plant, name="G_efa")
    assert efa_g.Name == "G_efa"
    assert X.flatten(efa_g).Size == plant.Size
    assert C.dfa_to_efa_system(plant).Plants.Count == 1


# ---------------------------------------------------------------------------
# Wiki Semantics: transfer line (spec vs shared plant variable), invariants,
# event conditions, marking conditions, out-of-range, shared updates, AddEvents
# ---------------------------------------------------------------------------
def test_wiki_transfer_line_both_variants():
    """Small transfer line (n=3, k=2) from EFA-and-timed-DES.md scaling section."""
    n, k = 3, 2
    starts = [A.event(f"s{i}", True) for i in range(1, n + 1)]
    ends = [A.event(f"f{i}", False) for i in range(1, n + 1)]

    # Variant 1: specification EFAs with counters
    plants_spec = []
    for i in range(n):
        m = X.efa(f"M{i+1}", ["idle", "busy"], "idle", ["idle"])
        X.add_transition(m, "idle", starts[i], "busy")
        X.add_transition(m, "busy", ends[i], "idle")
        plants_spec.append(m)
    specs = []
    for i in range(n - 1):
        c = X.variable(f"c{i+1}", 0, k, 0, marked=[0])
        b = X.efa(f"B{i+1}", ["b"], "b", ["b"])
        X.add_transition(b, "b", ends[i], "b", c < k, [c.increment()])
        X.add_transition(b, "b", starts[i + 1], "b", c > 0, [c.decrement()])
        specs.append(b)
    sys_spec = X.efa_system(plants_spec, specs)
    flat_s = X.flattened_supervisor(sys_spec)
    sym_s = X.symbolic_supervisor(sys_spec)
    assert flat_s.Size == X.supervisor_statistics(sym_s)["reachable_states"]

    # Variant 2: shared plant variables whose out-of-range update is the specification
    counters = [X.variable(f"v{i+1}", 0, k, 0, marked=[0]) for i in range(n - 1)]
    plants_line = []
    for i in range(n):
        m = X.efa(f"P{i+1}", ["idle", "busy"], "idle", ["idle"])
        start_upds = [counters[i - 1].decrement()] if i > 0 else []
        end_upds = [counters[i].increment()] if i < n - 1 else []
        X.add_transition(m, "idle", starts[i], "busy", None, start_upds)
        X.add_transition(m, "busy", ends[i], "idle", None, end_upds)
        plants_line.append(m)
    sys_line = X.efa_system(plants_line)
    for c in counters:
        assert X.role_of(sys_line, c) == "Plant"
    flat_l = X.flattened_supervisor(sys_line)
    sym_l = X.symbolic_supervisor(sys_line)
    assert flat_l.Size == X.supervisor_statistics(sym_l)["reachable_states"] == flat_s.Size


def test_efa_semantics_add_events_conditions_roles_validation_and_errors():
    e1 = A.event("e1", True)
    e2 = A.event("e2", True)
    u = A.event("u", False)

    # AddEvents blocks an event in synchronous composition without transitions
    p = X.efa("P", ["s0"], "s0", ["s0"])
    X.add_transition(p, "s0", e1, "s0")
    X.add_transition(p, "s0", e2, "s0")
    blocker = X.efa("Block", ["b0"], "b0", ["b0"])
    X.add_events(blocker, [e2])
    assert e2 in X.events(blocker)
    sys_blk = X.efa_system([p], [blocker])
    sup_blk = X.symbolic_supervisor(sys_blk)
    assert X.guard_is_always_true(X.get_guard(sup_blk, e1)) is True
    assert X.guard_is_always_false(X.get_guard(sup_blk, e2)) is True

    # AddVariable, AddEventCondition, AddMarkingCondition, AddStateInvariant (plant role)
    x = X.variable("x", 0, 3, 0, marked=[0, 1])
    unused = X.variable("unused", 0, 1, 0)
    m = X.efa("M", ["a", "b"], "a", ["a", "b"])
    X.add_transition(m, "a", e1, "b", x < 3, [X.increment(x)])
    X.add_transition(m, "b", e2, "a", x > 0, [X.decrement(x)])
    sys_cond = X.efa_system([m])
    X.add_variable(sys_cond, unused)
    X.add_state_invariant(sys_cond, "plant", x <= 2)
    X.add_event_condition(sys_cond, "specification", e1, x < 2)
    X.add_marking_condition(sys_cond, x.eq(0))
    X.validate(sys_cond)
    assert X.role_of(sys_cond, x) == "Plant"
    assert X.role_of(sys_cond, unused) == "Specification"
    assert X.flattened_supervisor(sys_cond).Size == X.supervisor_statistics(X.symbolic_supervisor(sys_cond))["reachable_states"]

    # Variable assigned by both plant and specification raises on validate()
    v_bad = X.variable("v_bad", 0, 2, 0)
    pa = X.efa("PA", ["q"], "q", ["q"])
    X.add_transition(pa, "q", e1, "q", None, [X.assign(v_bad, 1)])
    sp = X.efa("SP", ["q"], "q", ["q"])
    X.add_transition(sp, "q", e1, "q", None, [X.assign(v_bad, 1)])
    with pytest.raises(Exception):
        X.validate(X.efa_system([pa], [sp]))

    # Partial shared assignment across two plants throws NotSupportedException on validate()
    sh = X.variable("sh", 0, 2, 0)
    p1 = X.efa("P1", ["q0", "q1"], "q0", ["q0"])
    X.add_transition(p1, "q0", e1, "q1", None, [sh.assign(1)])
    X.add_transition(p1, "q1", e1, "q0")  # does NOT assign sh on e1
    p2 = X.efa("P2", ["r0"], "r0", ["r0"])
    X.add_transition(p2, "r0", e1, "r0", None, [sh.assign(1)])
    with pytest.raises(Exception):
        X.validate(X.efa_system([p1, p2]))

    # Nondeterminism throws InvalidOperationException on flatten()
    nd = X.efa("ND", ["q0", "q1", "q2"], "q0", ["q0"])
    X.add_transition(nd, "q0", u, "q1")
    X.add_transition(nd, "q0", u, "q2")
    with pytest.raises(Exception):
        X.flatten(nd)


# ---------------------------------------------------------------------------
# Expressions, Variables, Transitions, Configurations, and Transition Systems
# ---------------------------------------------------------------------------
def test_efa_expressions_ast_variables_and_deconstruction():
    x = X.variable("x", -2, 5, initial=1, marked=[0, 1])
    y = X.variable("y", 0, 5, initial=2)
    flag = X.boolean_variable("flag", False, marked=[False])
    m = X.efa("M", ["idle", "busy", "done"], "idle", ["idle", "done"])
    ev = A.event("go", True)
    X.add_transition(m, "idle", ev, "busy", x < 3, [x.increment(2)])

    # Var properties & equality
    assert x.name == "x" and x.lower == -2 and x.upper == 5
    assert x.initial_value == 1 and x.domain_size == 8
    assert x.marked_values == [0, 1]
    assert x.is_marked_value(1) is True and x.is_marked_value(2) is False
    assert y.marked_values is None and y.is_marked_value(4) is True
    assert flag.is_boolean is True and flag.marked_values == [0]
    assert flag.is_marked_value(0) is True and flag.is_marked_value(1) is False
    assert x == X.Var(x.variable)
    assert x == x.variable
    assert x != y
    assert x != 1
    assert hash(x) == hash(X.Var(x.variable))

    # Expr truth value raises TypeError
    with pytest.raises(TypeError):
        bool(x < 2)

    # All expression builders & operators (including reverse //, %, div_, mod_, equal_to, not_equal_to, location_of)
    st = X.efa_state({m: "busy"}, {x: 3, y: 2, flag: 1})
    assert X.evaluate(X.constant(7), st) == 7
    assert X.evaluate(X.TRUE, st) is True
    assert X.evaluate(X.FALSE, st) is False
    assert X.evaluate(x + y, st) == 5
    assert X.evaluate(1 + x, st) == 4
    assert X.evaluate(x - y, st) == 1
    assert X.evaluate(10 - x, st) == 7
    assert X.evaluate(x * y, st) == 6
    assert X.evaluate(2 * y, st) == 4
    assert X.evaluate(-x, st) == -3
    assert X.evaluate(x // 2, st) == 1
    assert X.evaluate(7 // y, st) == 3
    assert X.evaluate(X.div_(x, y), st) == 1
    assert X.evaluate(x % 2, st) == 1
    assert X.evaluate(7 % y, st) == 1
    assert X.evaluate(X.mod_(x, y), st) == 1
    assert X.evaluate(X.min_(x, y), st) == 2
    assert X.evaluate(X.max_(x, y), st) == 3
    assert X.evaluate(X.equal_to(x, 3), st) is True
    assert X.evaluate(X.not_equal_to(x, y), st) is True
    assert X.evaluate(x.eq(3), st) is True
    assert X.evaluate(x.ne(3), st) is False
    assert X.evaluate(x <= 3, st) is True
    assert X.evaluate(x >= 4, st) is False
    assert X.evaluate(X.in_(x, [1, 3, 5]), st) is True
    assert X.evaluate(x.isin([0, 2]), st) is False
    assert X.evaluate(X.and_(flag, x > 0), st) is True
    assert X.evaluate(X.or_(~flag, x < 0), st) is False
    assert X.evaluate(X.not_(flag), st) is False
    assert X.evaluate(X.implies(flag, x > 0), st) is True
    assert X.evaluate(X.equivalent(flag, x.eq(3)), st) is True
    assert X.evaluate(X.if_then_else(flag, x + 1, y), st) == 4
    assert X.evaluate(X.at(m, "busy"), st) is True
    assert X.evaluate(X.at_any(m, "idle", "done"), st) is False
    assert X.evaluate(X.location_of(m), st) == 1

    # Expr AST properties and referenced variables/automata
    e_bin = x < y
    assert e_bin.kind == "Binary"
    assert e_bin.operator == "Less"
    assert len(e_bin.operands) == 2
    e_add = x + 1
    assert e_add.kind == "Binary"
    assert e_add.operator == "Add"
    assert X.evaluate((x + 1) < y, st) is False
    assert X.evaluate(1 < y, st) is True
    assert X.constant(42).kind == "Constant"
    assert X.constant(42).operator is None
    assert X.constant(42).value == 42
    loc_expr = X.location_of(m)
    assert loc_expr.kind == "Location"
    assert loc_expr.automaton == m
    mem_expr = X.in_(x, [3, 1, 3])
    assert mem_expr.kind == "Membership"
    assert mem_expr.values == [1, 3]

    combo = (x > 0) & X.at(m, "busy") & flag
    assert combo.referenced_variables() == [x, flag]
    assert X.referenced_variables(combo) == [x, flag]
    assert combo.referenced_automata() == [m]
    assert X.referenced_automata(combo) == [m]

    # ExtendedFiniteAutomaton location helpers & EfaTransition.Deconstruct (3-tuple and 5-tuple)
    assert X.is_marked_location(m, "idle") is True
    assert X.is_marked_location(m, "busy") is False
    assert X.index_of_location(m, "busy") == 1
    assert X.index_of_location(m, "nonexistent") == -1

    tr = list(m.Transitions)[0]
    src, trig, dst = X.deconstruct_transition(tr)
    assert (src, trig, dst) == ("idle", ev, "busy")
    src5, trig5, dst5, grd5, upds5 = X.deconstruct_transition(tr, full=True)
    assert (src5, trig5, dst5) == ("idle", ev, "busy")
    assert str(grd5) == "x < 3"
    assert len(upds5) == 1 and str(upds5[0]) == "x := x + 2"


def test_efa_configuration_and_transition_system_310():
    system, (m1, m2, buf), count, (s1, f1, s2, f2) = _wiki_buffer_system()

    # Single-automaton EfaTransitionSystem and EfaConfiguration
    c_single = X.configuration(m1, "busy")
    assert X.configuration_location(c_single) == "busy"
    assert X.configuration_location(c_single, m1) == "busy"
    assert str(c_single) == "busy"
    ts_m1 = X.transition_system(m1)
    assert "IDeterministicTransitionSystem" in S.interfaces(ts_m1)
    assert (P.start(m1) >> s1).state == c_single
    assert (P.start_at(ts_m1, c_single) >> f1).is_marked

    # Multi-automaton system_configuration, ToEfaState, value access, equality
    cfg = X.system_configuration({m1: "busy", m2: "idle", buf: "b"}, {count: 1})
    cfg_same = X.system_configuration({m1: "busy", m2: "idle", buf: "b"}, {count: 1})
    cfg_diff = X.system_configuration({m1: "idle", m2: "idle", buf: "b"}, {count: 1})
    assert cfg == cfg_same and cfg != cfg_diff
    assert X.configuration_location(cfg, m1) == "busy"
    assert X.configuration_location(cfg, m2) == "idle"
    assert X.configuration_value(cfg, count) == 1
    assert X.configuration_value(cfg, "count") == 1
    assert X.configuration_values(cfg) == {
        "locations": {"M1": "busy", "M2": "idle", "Buffer": "b"},
        "values": {"count": 1},
    }
    assert X.state_values(cfg) == X.configuration_values(cfg)

    # Convert configuration to EfaState and evaluate expression directly on configuration
    st = X.to_efa_state(cfg)
    assert X.state_values(st) == X.configuration_values(cfg)
    assert X.configuration_location(st, m1) == "busy"
    assert X.evaluate(count < 2, cfg) is True
    assert X.evaluate(count + 1, cfg) == 2

    # EfaTransitionSystem over composed EfaSystem with custom name + pipes + generic algorithms
    ts = X.transition_system(system, name="BufferSys")
    assert ts.Name == "BufferSys"
    assert X.variables(ts) == [count]
    assert {str(e) for e in X.events(ts)} == {"s1", "f1", "s2", "f2"}
    assert len(S.reachable(ts)) == 12
    assert S.is_nonblocking(ts) is True
    assert S.is_deadlock_free(ts) is True
    assert S.accepts(ts, [s1, f1, s2, f2]) is True
    assert S.generates(ts, [s1, f1]) is True
    assert S.to_automaton(ts).Size == 12

    # StartAt on EfaTransitionSystem and direct Start on EfaSystem
    r_direct = P.start(system) | s1 | f1
    assert r_direct.is_defined
    assert X.configuration_value(r_direct.state, count) == 1
    r_from_cfg = P.start_at(ts, cfg) >> f1
    assert X.configuration_location(r_from_cfg.state, m1) == "idle"
    assert X.configuration_value(r_from_cfg.state, count) == 2

    # Query symbolic supervisor directly with EfaConfiguration (auto-converted via ToEfaState)
    sup = X.symbolic_supervisor(system)
    assert X.is_allowed(sup, r_direct.state) is True
    assert X.is_reachable(sup, r_direct.state) is True
    assert X.is_enabled(sup, r_direct.state, s2) is True
    assert X.guard_holds(X.get_guard(sup, s1), r_direct.state) is True


# ---------------------------------------------------------------------------
# Wiki Semantics: out-of-range updates, shared-variable updates, empty supervisor,
# EfaRole enum, variadic add_events, and TDES nonblocking=False
# ---------------------------------------------------------------------------
def test_efa_out_of_range_shared_updates_and_empty_supervisor():
    inc_c = A.event("inc_c", True)
    inc_u = A.event("inc_u", False)
    sync = A.event("sync", True)
    back = A.event("back", True)

    # Out-of-range controllable update: <out_of_range> sink in Plant, disabled by supervisor
    v = X.variable("v", 0, 1, initial=0, marked=[0, 1])
    p_c = X.efa("PC", ["s"], "s", ["s"])
    X.add_transition(p_c, "s", inc_c, "s", None, [v.increment()])
    X.add_transition(p_c, "s", back, "s", v > 0, [v.decrement()])
    sys_c = X.efa_system([p_c])
    flat_plant, flat_spec = X.flatten(sys_c)
    assert any("out_of_range" in str(st) for st in A.states(flat_plant))
    assert not any("out_of_range" in str(st) for st in A.states(flat_spec))
    sup_c = X.symbolic_supervisor(sys_c)
    assert X.guard(sup_c, inc_c) == "v = 0"

    # Out-of-range uncontrollable update from initial state -> empty supervisor (IsEmpty == True)
    w = X.variable("w", 0, 0, initial=0)
    p_u = X.efa("PU", ["s"], "s", ["s"])
    X.add_transition(p_u, "s", inc_u, "s", None, [w.increment()])
    sys_u = X.efa_system([p_u])
    sup_u = X.symbolic_supervisor(sys_u)
    assert X.supervisor_statistics(sup_u)["is_empty"] is True
    assert X.flattened_supervisor(sys_u).Size == 0

    # Shared-variable assignment: agreeing updates succeed; conflicting updates block joint step
    sh = X.variable("sh", 0, 2, initial=0)
    a1 = X.efa("A1", ["q0", "q1"], "q0", ["q0", "q1"])
    X.add_transition(a1, "q0", sync, "q1", None, [sh.assign(1)])
    X.add_transition(a1, "q1", back, "q0", None, [sh.assign(0)])
    a2 = X.efa("A2", ["r0", "r1"], "r0", ["r0", "r1"])
    X.add_transition(a2, "r0", sync, "r1", None, [sh.assign(1)])
    X.add_transition(a2, "r1", back, "r0", None, [sh.assign(0)])
    sys_agree = X.efa_system([a1, a2])
    X.validate(sys_agree)
    run_agree = P.start(sys_agree) | sync
    assert run_agree.is_defined and X.configuration_value(run_agree.state, sh) == 1

    # Conflicting shared assignment (1 vs 2) makes joint transition impossible
    a2_conflict = X.efa("A2c", ["r0", "r1"], "r0", ["r0", "r1"])
    X.add_transition(a2_conflict, "r0", sync, "r1", None, [sh.assign(2)])
    sys_conflict = X.efa_system([a1, a2_conflict])
    X.validate(sys_conflict)
    assert not (P.start(sys_conflict) | sync).is_defined

    # EfaRole enum directly + variadic add_events
    extra = X.efa("Extra", ["e0"], "e0", ["e0"])
    X.add_events(extra, sync, back)
    assert {str(e) for e in X.events(extra)} == {"sync", "back"}
    sys_role = X.efa_system([a1])
    X.add_state_invariant(sys_role, X.EfaRole.Specification, sh <= 1)
    X.add_event_condition(sys_role, X.EfaRole.Plant, sync, sh.eq(0))
    X.validate(sys_role)


def test_tdes_nonblocking_false_vs_true():
    tick = TM.DEFAULT_TICK
    a = A.event("a", True)
    b = A.event("b", False)

    # Plant can do 'a' (1..1) from 0 to deadlock activity 1 (unmarked)
    atg = TM.activity_transition_graph("Blk", ["0", "1"], "0", ["0"])
    TM.add_transition(atg, "0", a, "1", lower=1, upper=1)
    TM.add_transition(atg, "0", b, "0", lower=1, upper=2)
    ttg = TM.to_timed_transition_graph(atg)

    q0 = A.state("q0", True)
    spec = A.dfa([(q0, tick, q0), (q0, a, q0), (q0, b, q0)], q0, "All")

    sup_nb = TM.supremal_controllable_sublanguage(ttg, spec, [], nonblocking=True)
    sup_blk = TM.supremal_controllable_sublanguage(ttg, spec, [], nonblocking=False)
    assert sup_blk.Size > sup_nb.Size
    assert TM.monolithic_supervisor([ttg], [spec], [], nonblocking=False).Size == sup_blk.Size


# ---------------------------------------------------------------------------
# API surface sanity check: every public function in efa & timed is exported
# ---------------------------------------------------------------------------
def test_public_exports_and_docstrings_complete():
    for module in (X, TM):
        public_funcs = [
            name
            for name, obj in inspect.getmembers(module, inspect.isfunction)
            if not name.startswith("_") and obj.__module__ == module.__name__
        ]
        for name in public_funcs:
            assert name in module.__all__, f"{module.__name__}.{name} missing from __all__"
            fn = getattr(module, name)
            assert fn.__doc__ and fn.__doc__.strip(), f"{module.__name__}.{name} missing docstring"
