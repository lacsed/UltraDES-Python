"""CIF import and data-based symbolic synthesis wrappers (UltraDES 3.0.0)."""
import pytest

from ultrades import automata as ua
from ultrades import cif

from _models import SMALL_CIF


def test_parse_and_summarize_model():
    model = cif.parse_cif(SMALL_CIF)
    summary = cif.model_summary(model)
    assert [(a["name"], a["kind"]) for a in summary["automata"]] == [("M", "Plant"), ("R", "Requirement")]
    assert summary["events"] == [
        {"name": "M.c_start", "controllable": True},
        {"name": "M.u_end", "controllable": False},
    ]
    assert summary["plant_state_space_size"] == 2 and summary["state_space_size"] == 4
    assert [str(v.Name) for v in cif.variables(model)] == ["M", "R"]
    assert len(cif.automata(model)) == 2 and len(cif.events(model)) == 2


def test_synthesize_and_query_supervisor():
    model = cif.parse_cif(SMALL_CIF)
    sup = cif.synthesize(model)
    assert cif.reachable_state_count(sup) == 2
    assert cif.controlled_state_count(sup) >= 2
    start = cif.valuation(model, M="idle", R="a")
    assert start == [0, 0]
    assert cif.is_allowed(sup, start) and cif.is_reachable(sup, start)
    assert cif.enabled_events(sup, start) == ["M.c_start"]
    assert cif.successors(sup, start, "M.c_start") == [[1, 1]]
    assert not cif.is_reachable(sup, cif.valuation(model, {"M": "busy", "R": "a"}))
    stats = cif.statistics(sup)
    assert stats["reachable_states"] == 2


def test_symbolic_and_explicit_cif_agree():
    model = cif.parse_cif(SMALL_CIF)
    plant, spec = cif.to_plant_and_specification(model)
    explicit = ua.monolithic_supervisor(plant, spec)
    symbolic_dfa = cif.to_automaton(cif.synthesize(model, variable_order="natural"))
    assert ua.isomorphism(ua.minimize(symbolic_dfa), ua.minimize(explicit))
    assert cif.to_event(model.FindEvent("M.c_start")).IsControllable


def test_read_cif_file_and_import_resolver(tmp_path):
    library = "plant def Machine():\n  controllable c_on; uncontrollable u_off;\n" \
        "  location off: initial; marked; edge c_on goto on;\n  location on: edge u_off goto off;\nend\n"
    (tmp_path / "lib.cif").write_text(library, encoding="utf-8")
    main = tmp_path / "main.cif"
    main.write_text('import "lib.cif";\nm1: Machine();\n', encoding="utf-8")
    from_file = cif.read_cif(main)
    from_text = cif.parse_cif('import "lib.cif";\nm1: Machine();\n', "main.cif", lambda path: library)
    for model in (from_file, from_text):
        assert [str(e.Name) for e in model.Events] == ["m1.c_on", "m1.u_off"]


def test_unsupported_and_invalid_cif_raise_specific_exceptions():
    with pytest.raises(Exception) as unsupported:
        cif.parse_cif("plant X:\n  cont t;\n  location: initial;\nend\n")
    assert type(unsupported.value).__name__ in ("CifUnsupportedException", "CifParseException")
    with pytest.raises(Exception) as invalid:
        cif.parse_cif("plant :: oops")
    assert type(invalid.value).__name__ == "CifParseException"


def test_valuation_rejects_unknown_names():
    model = cif.parse_cif(SMALL_CIF)
    with pytest.raises(KeyError):
        cif.valuation(model, nope=1)
    with pytest.raises(ValueError):
        cif.valuation(model, M="nowhere")
