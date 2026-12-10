"""Small reference models shared by the UltraDES 3.0.0 wrapper tests."""
from ultrades.automata import dfa, event, state


def transfer_line():
    """Three machines and two one-slot buffers (Wonham's transfer line, small)."""
    plants, specs = [], []
    starts, ends = [], []
    for i in (1, 2, 3):
        idle, work = state(f"I{i}", True), state(f"W{i}")
        start, end = event(f"a{i}"), event(f"b{i}", False)
        starts.append(start)
        ends.append(end)
        plants.append(dfa([(idle, start, work), (work, end, idle)], idle, f"M{i}"))
    for i in (0, 1):
        empty, full = state(f"E{i}", True), state(f"F{i}")
        specs.append(dfa([(empty, ends[i], full), (full, starts[i + 1], empty)], empty, f"B{i + 1}"))
    return plants, specs


def partially_observed():
    """s0 -a-> s1, s0 -u-> s2, s2 -a-> s1, s1 -b-> s0, with u unobservable."""
    s0, s1, s2 = state("s0", True), state("s1"), state("s2")
    a, b, u = event("a"), event("b", False), event("u", False)
    return dfa([(s0, a, s1), (s0, u, s2), (s2, a, s1), (s1, b, s0)], s0, "G"), u


SMALL_CIF = """
plant M:
  controllable c_start; uncontrollable u_end;
  location idle: initial; marked; edge c_start goto busy;
  location busy: edge u_end goto idle;
end
requirement R:
  location a: initial; marked; edge M.c_start goto b;
  location b: edge M.u_end goto a;
end
"""
