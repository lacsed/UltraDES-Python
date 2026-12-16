"""Regression tests for the UltraDES 3.1.1 fixes.

UltraDES 3.1.1 fixes two bugs of UltraDES 3.1.0:

- `EfaSystem.ToCifModel` emitted the initial values of discrete variables as
  `AdditionalInitialPredicates`, which `EfaSystem.FromCifModel` rejected, so
  EFA systems with variables did not round-trip through CIF. Since 3.1.1
  single-owner initial values are folded into the owner automaton's initial
  predicate, `FromCifModel` accepts conjunctions of `v = c` and Boolean
  `v` / `not v`, imports unowned variables and restores `MarkedValues`
  (see the UltraDES 3.1.1 release notes).
- `SerializeAutomatonLegacy`/`DeserializeAutomatonLegacy` called
  `BinaryFormatter` directly, which is unavailable on .NET 9 or later. Since
  3.1.1 they fall back to a safe MS-NRBF writer/reader, and a legacy file loaded
  with the safe reader can be resaved and read again.

The cases follow `EfaCifRoundTripTests` and `LegacyResaveTests` of the
UltraDES test suite. The legacy fixtures in `tests/data/legacy` were written by
UltraDES 2.x (`BinaryFormatter` on .NET 8); those in `tests/data/legacy/v3`
were written with `BinaryFormatter` against the UltraDES 3.1.x class layout.
"""
from pathlib import Path

import pytest

import ultrades.automata as A
import ultrades.cif as cif
import ultrades.efa as X

LEGACY = Path(__file__).parent / "data" / "legacy"
OLD_FIXTURES = ["g1", "g2", "ring", "ev20", "ev40", "ev70", "eps", "par", "par_with", "sup", "trim", "single"]
V3_FIXTURES = ["g1", "g2", "par", "par_with", "sup", "eps", "empty_ev", "ring", "ev20", "ev40", "ev70",
               "trim", "single", "unicode"]
ALL_FIXTURES = [LEGACY / f"{n}.bin" for n in OLD_FIXTURES] + [LEGACY / "v3" / f"{n}.bin" for n in V3_FIXTURES]
FIXTURE_IDS = [f"v3/{p.stem}" if p.parent.name == "v3" else f"old/{p.stem}" for p in ALL_FIXTURES]


# ---------------------------------------------------------------------------
# EFA CIF round trip with variables
# ---------------------------------------------------------------------------
def _variables(system):
    return {v.name: v for v in X.variables(system)}


def _assert_round_trip(system, round_tripped):
    original, rt = _variables(system), _variables(round_tripped)
    assert sorted(original) == sorted(rt)
    for name, ov in original.items():
        rv = rt[name]
        assert (rv.lower, rv.upper) == (ov.lower, ov.upper), name
        assert rv.initial_value == ov.initial_value, name
        assert rv.marked_values == ov.marked_values, name
        assert X.role_of(round_tripped, rv.variable) == X.role_of(system, ov.variable), name
    assert len(list(round_tripped.Plants)) == len(list(system.Plants))
    assert len(list(round_tripped.Specifications)) == len(list(system.Specifications))
    assert X.state_space_size(round_tripped) == X.state_space_size(system)

    sym_original = X.supervisor_statistics(X.symbolic_supervisor(system))
    sym_rt = X.supervisor_statistics(X.symbolic_supervisor(round_tripped))
    assert sym_rt["reachable_states"] == sym_original["reachable_states"]
    assert sym_rt["controlled_states"] == sym_original["controlled_states"]
    assert sym_rt["is_empty"] == sym_original["is_empty"]
    assert A.isomorphism(X.flattened_supervisor(system), X.flattened_supervisor(round_tripped))


def _machine(name, start, finish):
    m = X.efa(name, ["idle", "busy"], "idle", ["idle"])
    X.add_transition(m, "idle", start, "busy")
    X.add_transition(m, "busy", finish, "idle")
    return m


def _int_and_bool_system():
    inc, dec, toggle = A.event("inc"), A.event("dec", False), A.event("toggle")
    # Neither count nor flag starts at its domain lower bound.
    count = X.variable("count", -2, 3, 1)
    flag = X.boolean_variable("flag", True)
    p = X.efa("P", ["run", "hold"], "hold", ["run", "hold"])
    X.add_transition(p, "hold", inc, "run", count < 2, [count.increment()])
    X.add_transition(p, "run", dec, "hold", count > -1, [count.decrement()])
    X.add_transition(p, "hold", toggle, "hold", None, [flag.assign(~flag)])
    spec = X.efa("Spec", ["ok"], "ok", ["ok"])
    X.add_transition(spec, "ok", toggle, "ok", count != 0)
    return X.efa_system([p], [spec])


def test_cif_round_trip_int_and_bool_variables_with_nontrivial_initial_values():
    system = _int_and_bool_system()
    model = X.to_cif(system)
    # Single-owner discrete variables are folded into their owner's initial predicate.
    assert model.AdditionalInitialPredicates.Count == 0
    round_tripped = X.from_cif(model)
    rt = _variables(round_tripped)
    assert rt["count"].initial_value == 1
    assert rt["flag"].initial_value == 1
    _assert_round_trip(system, round_tripped)


def test_cif_round_trip_preserves_marked_values_and_marking_conditions():
    s1, f1, s2, f2, flip = (A.event("s1"), A.event("f1", False), A.event("s2"), A.event("f2", False),
                            A.event("flip"))
    level = X.variable("level", 0, 4, 2, marked=[1, 3])
    ready = X.boolean_variable("ready", False, marked=[True])
    m1 = _machine("M1", s1, f1)
    m2 = _machine("M2", s2, f2)
    spec = X.efa("Buf", ["b"], "b", ["b"])
    X.add_transition(spec, "b", f1, "b", level < 4, [level.increment()])
    X.add_transition(spec, "b", s2, "b", level > 0, [level.decrement()])
    X.add_transition(spec, "b", flip, "b", None, [ready.assign(~ready)])
    X.add_events(m2, flip)
    X.add_transition(m2, "idle", flip, "idle")
    system = X.efa_system([m1, m2], [spec])
    # A multi-variable marking condition that cannot collapse to one variable's MarkedValues.
    X.add_marking_condition(system, ~(X.at(m1, "busy") & (level == 3)))

    round_tripped = X.from_cif(X.to_cif(system))
    rt = _variables(round_tripped)
    assert rt["level"].marked_values == [1, 3]
    assert rt["ready"].marked_values == [1]
    assert len(list(round_tripped.MarkingConditions)) == 1
    _assert_round_trip(system, round_tripped)


def _roles_system():
    a, b, c, d = A.event("a"), A.event("b", False), A.event("c"), A.event("d", False)
    plant_owned = X.variable("plantOwned", 0, 2, 1, marked=[1])
    spec_owned = X.variable("specOwned", 0, 2, 2, marked=[2])
    unassigned_plant = X.variable("unassignedPlant", 0, 3, 2)
    unassigned_spec = X.variable("unassignedSpec", 0, 3, 3)
    unused = X.variable("unusedVar", -1, 1, 0)
    shared_plant = X.variable("sharedPlant", 0, 3, 1, marked=[1])

    p1 = X.efa("P1", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(p1, "idle", a, "busy", unassigned_plant >= 2,
                     [plant_owned.assign(2), shared_plant.increment()])
    X.add_transition(p1, "busy", b, "idle", None, [shared_plant.decrement()])
    p2 = X.efa("P2", ["idle", "busy"], "idle", ["idle"])
    X.add_transition(p2, "idle", c, "busy", shared_plant > 0, [shared_plant.decrement()])
    X.add_transition(p2, "busy", d, "idle", None, [shared_plant.increment()])
    r1 = X.efa("R1", ["r0", "r1"], "r0", ["r0"])
    X.add_transition(r1, "r0", a, "r1", unassigned_spec == 3, [spec_owned.assign(1)])
    X.add_transition(r1, "r1", d, "r0", None, [spec_owned.assign(2)])

    system = X.efa_system([p1, p2], [r1])
    for var in (unassigned_plant, unassigned_spec, unused):
        X.add_variable(system, var)
    X.add_state_invariant(system, "specification", ~(X.at(p1, "busy") & X.at(p2, "busy")))
    X.add_event_condition(system, "plant", c, plant_owned >= 1)
    return system


def test_cif_round_trip_imports_unowned_and_shared_variables_and_keeps_roles():
    system = _roles_system()
    roles = {v.name: X.role_of(system, v.variable) for v in X.variables(system)}
    assert roles == {"plantOwned": "Plant", "specOwned": "Specification", "unassignedPlant": "Plant",
                     "unassignedSpec": "Specification", "unusedVar": "Specification", "sharedPlant": "Plant"}

    model = X.to_cif(system)
    # Unassigned and shared variables keep their initial values as additional initial predicates.
    assert model.AdditionalInitialPredicates.Count == 4
    round_tripped = X.from_cif(model)
    _assert_round_trip(system, round_tripped)
    # A second round trip stays identical.
    _assert_round_trip(system, X.from_cif(X.to_cif(round_tripped)))


def test_cif_round_trip_shared_specification_variable():
    s1, f1, s2, f2 = A.event("s1"), A.event("f1", False), A.event("s2"), A.event("f2", False)
    shared = X.variable("sharedSpec", 0, 2, 1, marked=[1])
    m1 = _machine("M1", s1, f1)
    m2 = _machine("M2", s2, f2)
    r1 = X.efa("R1", ["q"], "q", ["q"])
    X.add_transition(r1, "q", f1, "q", shared < 2, [shared.increment()])
    r2 = X.efa("R2", ["q"], "q", ["q"])
    X.add_transition(r2, "q", s2, "q", shared > 0, [shared.decrement()])
    system = X.efa_system([m1, m2], [r1, r2])
    assert X.role_of(system, shared.variable) == "Specification"
    _assert_round_trip(system, X.from_cif(X.to_cif(system)))


def test_from_cif_accepts_reversed_constant_equality_and_negative_initial_value():
    model = cif.parse_cif("""
plant P:
  controllable c_go;
  disc int[-3..3] x in any;
  disc bool b in any;
  location l0: initial; marked;
    edge c_go when x < 0 do x := x + 1, b := true;
end
initial -2 = P.x and P.b = true;
""")
    system = X.from_cif(model)
    variables = _variables(system)
    assert variables["P.x"].initial_value == -2
    assert variables["P.b"].initial_value == 1
    plant, spec = cif.to_plant_and_specification(model)
    expected = A.monolithic_supervisor([plant], [spec])
    assert X.flattened_supervisor(system).Size == expected.Size


@pytest.mark.parametrize("predicate", ["P.x = 1 or P.y = 2", "P.x > 0", "P.x != 0", "P.x = P.y"])
def test_from_cif_rejects_unsupported_additional_initial_predicates(predicate):
    model = cif.parse_cif(f"""
plant P:
  controllable e;
  disc int[0..3] x in any;
  disc int[0..3] y in any;
  location l0: initial; marked;
    edge e do x := x + 1;
end
initial {predicate};
""")
    with pytest.raises(Exception) as error:
        X.from_cif(model)
    assert type(error.value).__name__ == "NotSupportedException"


# ---------------------------------------------------------------------------
# Legacy binary write, read and resave
# ---------------------------------------------------------------------------
def _automaton():
    s1, s2 = A.state("s1", True), A.state("s2")
    return A.dfa([(s1, A.event("e1"), s2), (s2, A.event("e2", False), s1)], s1, "G1")


def _ulds_bytes(g, path):
    """Canonical ULDS v1 serialization of ``g`` (names, events, markings and transitions)."""
    A.write_bin(g, path)
    return Path(path).read_bytes()


def _same(g, h, tmp_path):
    # Compare the ULDS serializations instead of ``isomorphism``: on .NET 8,
    # ``Isomorphism`` returns False for some automata loaded by
    # ``DeserializeAutomatonLegacy`` through ``BinaryFormatter`` even when their
    # ULDS serializations are byte-identical.
    return (g.Name == h.Name and len(A.states(g)) == len(A.states(h))
            and len(A.transitions(g)) == len(A.transitions(h))
            and _ulds_bytes(g, Path(tmp_path) / "left.ulds") == _ulds_bytes(h, Path(tmp_path) / "right.ulds"))


def test_legacy_writer_round_trips_a_fresh_automaton(tmp_path):
    # Works on .NET 8 and on .NET 9+, without allow_unsafe_binary_formatter.
    path = tmp_path / "g1-legacy.bin"
    A.write_bin_legacy(_automaton(), path)
    data = path.read_bytes()
    assert data[0] == 0 and int.from_bytes(data[1:5], "little") == 1  # MS-NRBF SerializationHeaderRecord
    assert _same(A.read_bin_legacy(path), _automaton(), tmp_path)
    assert _same(A.read_bin(path), _automaton(), tmp_path)


@pytest.mark.parametrize("fixture", ALL_FIXTURES, ids=FIXTURE_IDS)
def test_legacy_reader_reads_fixtures(fixture, tmp_path):
    loaded = A.read_bin_legacy(fixture)
    assert _same(loaded, A.read_bin(fixture), tmp_path)


@pytest.mark.parametrize("fixture", ALL_FIXTURES, ids=FIXTURE_IDS)
def test_legacy_fixture_load_resave_reload(fixture, tmp_path):
    loaded = A.read_bin_legacy(fixture)
    resaved = tmp_path / "resaved.bin"
    A.write_bin_legacy(loaded, resaved)
    assert _same(A.read_bin_legacy(resaved), loaded, tmp_path)
    assert _same(A.read_bin(resaved), loaded, tmp_path)
    # Resaving the resaved file again is stable too.
    twice = tmp_path / "resaved-twice.bin"
    A.write_bin_legacy(A.read_bin_legacy(resaved), twice)
    assert _same(A.read_bin(twice), loaded, tmp_path)

