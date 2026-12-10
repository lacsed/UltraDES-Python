"""ULDS default format and legacy binary compatibility (UltraDES 3.0.0)."""
from pathlib import Path

import pytest

from ultrades import automata as ua

LEGACY = Path(__file__).parent / "data" / "legacy"


def _automaton():
    s1, s2 = ua.state("s1", True), ua.state("s2")
    return ua.dfa([(s1, ua.event("e1"), s2), (s2, ua.event("e2", False), s1)], s1, "G1")


def test_write_bin_uses_ulds_and_round_trips(tmp_path):
    path = tmp_path / "g.bin"
    ua.write_bin(_automaton(), path)
    assert path.read_bytes()[:4] == b"ULDS"
    loaded = ua.read_bin(path)
    assert len(ua.states(loaded)) == 2 and len(ua.transitions(loaded)) == 2
    assert ua.isomorphism(loaded, _automaton())


@pytest.mark.parametrize("name, n_states, n_transitions", [("g1.bin", 3, 4), ("sup.bin", 3, 2)])
def test_read_bin_reads_ultrades_2_files(name, n_states, n_transitions):
    # Written by UltraDES 2.x with BinaryFormatter; decoded safely through System.Formats.Nrbf.
    loaded = ua.read_bin(LEGACY / name)
    assert len(ua.states(loaded)) == n_states
    assert len(ua.transitions(loaded)) == n_transitions


def test_legacy_file_converts_to_ulds(tmp_path):
    legacy = ua.read_bin(LEGACY / "g1.bin")
    ua.write_bin(legacy, tmp_path / "g1.ulds")
    assert ua.isomorphism(ua.read_bin(tmp_path / "g1.ulds"), legacy)


def test_legacy_binary_formatter_api_is_exposed(tmp_path):
    import System

    if System.Environment.Version.Major >= 9:
        with pytest.raises(Exception):
            ua.write_bin_legacy(_automaton(), tmp_path / "x.bin")
        return
    ua.allow_unsafe_binary_formatter(True)
    try:
        ua.write_bin_legacy(_automaton(), tmp_path / "x.bin")
        assert len(ua.states(ua.read_bin_legacy(tmp_path / "x.bin"))) == 2
        # The safe reader understands files from the legacy writer too.
        assert len(ua.states(ua.read_bin(tmp_path / "x.bin"))) == 2
    finally:
        ua.allow_unsafe_binary_formatter(False)
