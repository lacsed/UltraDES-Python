"""Headless tests of ultrades.notebook: SVG diagrams, rich display, simulator,
MaxPlus Gantt/makespan charts and the interactive graph."""
import json
import os
import re
import subprocess
import sys

import pytest

from ultrades.automata import dfa, event, monolithic_supervisor, parallel_composition, show_automaton, state
import ultrades.notebook as nb
from ultrades.notebook import _graph, _render

ENGINES = ["python"] + (["graphviz"] if _render.graphviz_available() else [])


# --- models -------------------------------------------------------------------------------
def _small_factory():
    """Two machines and a one-slot buffer (Wonham's small factory)."""
    i1, w1, i2, w2 = state("I1", True), state("W1"), state("I2", True), state("W2")
    a1, b1, a2, b2 = event("a1", True), event("b1", False), event("a2", True), event("b2", False)
    m1 = dfa([(i1, a1, w1), (w1, b1, i1)], i1, "M1")
    m2 = dfa([(i2, a2, w2), (w2, b2, i2)], i2, "M2")
    e0, e1 = state("E0", True), state("E1")
    spec = dfa([(e0, b1, e1), (e1, a2, e0)], e0, "E")
    plant = parallel_composition(m1, m2)
    return plant, monolithic_supervisor([m1, m2], [spec]), m1


def _triangle():
    s = [state(f"s{i}", marked=(i == 0)) for i in range(3)]
    a, b = event("a", True), event("b", False)
    return dfa([(s[0], a, s[1]), (s[1], b, s[2]), (s[2], a, s[0]), (s[1], a, s[1])], s[0], "T")


def _chain(n):
    s = [state(f"c{i}", marked=(i == 0)) for i in range(n)]
    e = event("go", True)
    return dfa([(s[i], e, s[(i + 1) % n]) for i in range(n)], s[0], "Chain")


@pytest.fixture
def ipython_shell():
    from IPython.core.interactiveshell import InteractiveShell

    ip = InteractiveShell.instance()
    try:
        yield ip
    finally:
        nb.disable_rich_display()
        InteractiveShell.clear_instance()


# --- graph model --------------------------------------------------------------------------
def test_graph_of_automaton_reads_states_edges_and_controllability():
    g = _graph.graph_of(_triangle())
    assert g.kind == "automaton"
    assert sorted(n.label for n in g.nodes) == ["s0", "s1", "s2"]
    init = [n for n in g.nodes if n.initial]
    assert [n.label for n in init] == ["s0"] and init[0].marked
    labels = {(e.label, e.controllable) for e in g.edges}
    assert ("b", False) in labels and ("a", True) in labels
    assert g.stats == {"states": 3, "events": 2, "uncontrollable": 1, "transitions": 4, "marked": 1}


def test_parallel_transitions_with_same_controllability_are_merged():
    s0, s1 = state("x0", True), state("x1")
    a, b, u = event("a", True), event("b", True), event("u", False)
    g = _graph.graph_of(dfa([(s0, a, s1), (s0, b, s1), (s0, u, s1)], s0, "M"))
    merged = sorted((e.label, e.controllable) for e in g.edges)
    assert merged == [("a, b", True), ("u", False)]


# --- static SVG ---------------------------------------------------------------------------
@pytest.mark.parametrize("engine", ENGINES)
def test_svg_contains_states_events_and_styles(engine):
    d = nb.render(_triangle(), engine=engine)
    assert d.engine == engine
    svg = d.svg
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    for text in (">s0<", ">s1<", ">s2<", ">a<", ">b<"):
        assert text in svg
    assert "stroke-dasharray" in svg  # the uncontrollable edge is dashed
    assert _render.Style.uncontrollable in svg and _render.Style.controllable in svg
    assert "<?xml" not in svg and "<!DOCTYPE" not in svg


def test_python_engine_draws_marked_double_circle_and_initial_arrow():
    svg = nb.render(_triangle(), engine="python").svg
    s0 = re.search(r'<g class="node" data-id="q\d+"><title>s0</title>(.*?)</g>', svg).group(1)
    assert s0.count("<ellipse") == 2  # double circle
    assert "marker-end" in s0  # initial arrow
    s1 = re.search(r'<g class="node" data-id="q\d+"><title>s1</title>(.*?)</g>', svg).group(1)
    assert s1.count("<ellipse") == 1


def test_to_dot_uses_conventions():
    dot = nb.to_dot(_triangle())
    assert "rankdir=LR" in dot
    assert "peripheries=2" in dot and "peripheries=1" in dot
    assert "style=dashed" in dot and "style=solid" in dot
    assert "__init_" in dot


def test_size_guard_shows_summary_instead_of_drawing():
    big = _chain(30)
    d = nb.render(big, max_states=10)
    assert d.svg is None
    html = d._repr_html_()
    assert "30" in html and "interactive_graph" in html
    bundle = d._repr_mimebundle_()
    assert "image/svg+xml" not in bundle and "text/html" in bundle
    assert nb.render(big, max_states=None).svg is not None


def test_highlight_fills_state():
    d = nb.render(_triangle(), engine="python", highlight=["s1"])
    s1 = re.search(r"<title>s1</title>(.*?)</g>", d.svg).group(1)
    assert _render.Style.highlight_fill in s1


def test_save_writes_svg(tmp_path):
    path = tmp_path / "t.svg"
    nb.render(_triangle()).save(str(path))
    assert path.read_text(encoding="utf-8").startswith("<svg")


# --- rich display -------------------------------------------------------------------------
def test_mimebundle_keys_via_ipython_formatter(ipython_shell):
    assert nb.enable_rich_display()
    plant, sup, _ = _small_factory()
    data, _ = ipython_shell.display_formatter.format(plant)
    assert {"image/svg+xml", "text/html", "text/plain"} <= set(data)
    assert "ultrades-diagram" in data["text/html"]
    assert "I1|I2" in data["image/svg+xml"]
    assert data["text/plain"].startswith("<DeterministicFiniteAutomaton")
    nb.disable_rich_display()
    data, _ = ipython_shell.display_formatter.format(plant)
    assert set(data) == {"text/plain"}


def test_diagram_mimebundle_include_exclude():
    d = nb.render(_triangle())
    assert set(d._repr_mimebundle_(include={"image/svg+xml"})) == {"image/svg+xml"}
    assert "text/html" not in d._repr_mimebundle_(exclude={"text/html"})


def test_show_automaton_in_ipython_displays_diagram(ipython_shell, monkeypatch):
    import ultrades.automata as ua

    shown = []
    monkeypatch.setattr(ua, "display", lambda obj: shown.append(obj))
    assert show_automaton(_triangle()) is None
    assert len(shown) == 1 and isinstance(shown[0], nb.Diagram) and ">s2<" in shown[0].svg


def test_petri_net_with_marking_and_weights():
    import ultrades.petrinets as pn

    p1, p2, t1, t2 = pn.place("p1"), pn.place("p2"), pn.transition("t1"), pn.transition("t2")
    net = pn.petri_net([(p1, t1, 1), (t1, p2, 2), (p2, t2, 2), (t2, p1, 1)], "P")
    g = _graph.graph_of(net, marking={"p1": 3})
    kinds = sorted((n.kind, n.label, n.tokens) for n in g.nodes)
    assert ("place", "p1", "3") in kinds and ("place", "p2", "") in kinds
    assert sorted(e.label for e in g.edges) == ["", "", "2", "2"]
    for engine in ENGINES:
        svg = nb.render(net, engine=engine, marking={"p1": 3}).svg
        assert ">p1<" in svg and ">t2<" in svg and ">3<" in svg


def test_efa_labels_show_guard_and_update():
    import ultrades.efa as efa

    x = efa.variable("x", 0, 3, 0)
    a, b = event("put", True), event("get", False)
    buf = efa.efa("Buf", ["E", "F"], "E", ["E"])
    efa.add_transition(buf, "E", a, "F", guard=x < 3, updates=[x.increment()])
    efa.add_transition(buf, "F", b, "E")
    g = _graph.graph_of(buf)
    labels = sorted(e.label for e in g.edges)
    assert labels[0] == "get" and labels[1].startswith("put [") and "/" in labels[1]
    for engine in ENGINES:
        assert ">E<" in nb.render(buf, engine=engine).svg
    system = nb.render(efa.efa_system([buf]))
    assert system.svg is None and "Variables: x" in system._repr_html_()


# --- simulator ----------------------------------------------------------------------------
def test_simulator_steps_back_and_reset():
    sim = nb.Simulator(_triangle())
    assert str(sim.state) == "s0" and sim.word == [] and sim.is_marked()
    assert [str(e) for e in sim.enabled_events()] == ["a"]
    sim.step("a")
    assert str(sim.state) == "s1" and [str(e) for e in sim.enabled_events()] == ["a", "b"]
    sim.run(["a", "b"])
    assert sim.word == ["a", "a", "b"] and str(sim.state) == "s2"
    with pytest.raises(ValueError):
        sim.step("b")
    assert sim.back() and str(sim.state) == "s1"
    assert [h["state"] for h in sim.history] == ["s0", "s1", "s1"]
    sim.reset()
    assert sim.word == [] and not sim.back()


def test_simulator_accepts_event_objects():
    sim = nb.Simulator(_triangle())
    sim.step(event("a", True))
    assert str(sim.state) == "s1"


def test_supervisor_mode_disables_events():
    plant, sup, _ = _small_factory()
    sim = nb.Simulator(plant, sup)
    assert [str(e) for e in sim.enabled_events()] == ["a1", "a2"]
    assert [str(e) for e in sim.disabled_events()] == ["a2"]  # buffer empty: M2 may not start
    assert [str(e) for e in sim.allowed_events()] == ["a1"]
    with pytest.raises(ValueError, match="disabled by the supervisor"):
        sim.step("a2")
    sim.run(["a1", "b1"])
    assert [str(e) for e in sim.disabled_events()] == ["a1"]  # buffer full: M1 may not start
    assert sim.uncontrollable_disabled() == []
    sim.step("a2")
    assert str(sim.state) == "I1|W2" and sim.supervisor_state is not None
    assert nb.trajectory(plant, ["a1", "b1", "a2"], supervisor=sup)[-1]["state"] == "I1|W2"


@pytest.mark.parametrize("engine", ENGINES)
def test_simulator_svg_highlights_current_state_and_disabled_edges(engine):
    plant, sup, _ = _small_factory()
    sim = nb.Simulator(plant, sup)
    svg = sim.svg(engine=engine)
    assert _render.Style.highlight_fill in svg and _render.Style.disabled in svg


def test_local_graph_for_large_automata():
    sim = nb.Simulator(_chain(400))
    svg = sim.svg(max_states=50)
    assert ">c0<" in svg and ">c1<" in svg and ">c5<" not in svg


def test_play_builds_frames():
    anim = nb.play(_triangle(), ["a", "b", "a"], interval_ms=300)
    assert len(anim) == 4 and anim.states == ["s0", "s1", "s2", "s0"]
    assert anim.events == [None, "a", "b", "a"]
    assert all(f.startswith("<svg") for f in anim.frames)
    assert "srcdoc" in anim._repr_html_() and '"interval": 300' in anim.html
    with pytest.raises(ValueError):
        nb.play(_triangle(), ["b"])


def test_simulate_widget_buttons_drive_the_simulator():
    widgets = pytest.importorskip("ipywidgets")
    plant, sup, _ = _small_factory()
    box = nb.simulate(plant, supervisor=sup, show_supervisor=True)
    assert isinstance(box, widgets.VBox)
    buttons = [c for c in box.children if isinstance(c, widgets.HBox)][0].children
    by_name = {b.description: b for b in buttons}
    assert by_name["a2"].disabled and by_name["a2"].button_style == "danger"
    assert by_name["a1"].button_style == "primary"
    by_name["a1"].click()
    assert box.simulator.word == ["a1"]
    buttons = [c for c in box.children if isinstance(c, widgets.HBox)][0].children
    assert [b.description for b in buttons] == ["a2", "b1"]
    assert {b.description: b.button_style for b in buttons}["b1"] == "warning"
    back = [c for c in box.children if isinstance(c, widgets.HBox)][1].children[0]
    back.click()
    assert box.simulator.word == []


# --- MaxPlus ------------------------------------------------------------------------------
@pytest.fixture
def heap():
    mp = pytest.importorskip("ultrades.maxplus")
    a, b, c = event("a"), event("b"), event("c")
    model = mp.heap_model(["M1", "M2", "M3"], {
        a: mp.task(2, "M1", "M2"),
        b: mp.task(1, "M2", "M3"),
        c: mp.heap_piece({"M1": 0.0, "M3": 1.0}, {"M1": 2.0, "M3": 3.0}),
    })
    return mp, model, (a, b, c)


def test_heap_schedule_matches_library_contours(heap):
    mp, model, (a, b, c) = heap
    word = [a, b, c, a]
    sch = nb.heap_schedule(model, word)
    bars = [(x.index, x.event, x.slot, x.start, x.end) for x in sch.bars]
    assert bars == [(0, "a", "M1", 0, 2), (0, "a", "M2", 0, 2), (1, "b", "M2", 2, 3), (1, "b", "M3", 2, 3),
                    (2, "c", "M1", 2, 4), (2, "c", "M3", 3, 5), (3, "a", "M1", 4, 6), (3, "a", "M2", 4, 6)]
    assert sch.heights == [0, 2, 3, 5, 6]
    assert sch.makespan == pytest.approx(mp.height(model, word))
    assert sch.contours[-1] == pytest.approx(mp.upper_contour(model, word))
    assert nb.makespan_curve(model, word) == sch.heights
    assert sch.to_records()[0]["duration"] == 2
    shifted = nb.heap_schedule(model, [a], initial_contour=[1.0, 0.0, 0.0])
    assert [(x.start, x.end) for x in shifted.bars] == [(1, 3), (1, 3)]


def test_gantt_and_makespan_figures_with_agg(heap):
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mp, model, (a, b, c) = heap
    ax = nb.plot_gantt(model, [a, b, c, a])
    assert len(ax.patches) == 8 and [t.get_text() for t in ax.get_yticklabels()] == ["M1", "M2", "M3"]
    assert ax.schedule.makespan == 6
    ax2 = nb.plot_makespan(model, {"abca": [a, b, c, a], "cab": [c, a, b]})
    assert len(ax2.lines) == 2 and list(ax2.lines[0].get_ydata()) == [0, 2, 3, 5, 6]
    hs = state("h", True)
    lang = dfa([(hs, a, hs), (hs, b, hs)], hs, "L")
    ax3 = nb.plot_worst_case_heights(mp.heap_automaton(model), lang, 6, best_case=True)
    worst = mp.worst_case_heights(mp.heap_automaton(model), lang, 6)
    assert list(ax3.lines[0].get_ydata()) == worst and len(ax3.lines) == 3
    system = mp.linear_system([[1, 3], [2, 0]], [[0], [float("-inf")]], [[0, 0]])
    ax4 = nb.plot_daters(system, [0, 0], [[k] for k in range(5)])
    assert len(ax4.lines) == 2
    plt.close("all")


# --- interactive graph --------------------------------------------------------------------
def test_interactive_graph_payload():
    plant, sup, _ = _small_factory()
    ig = nb.interactive_graph(sup)
    nodes = [e for e in ig.elements if e["group"] == "nodes" and e["data"]["kind"] != "init"]
    edges = [e for e in ig.elements if e["group"] == "edges" and not e["data"]["id"].startswith("__")]
    assert len(nodes) == int(sup.Size)
    assert all("position" in n for n in nodes)
    assert {e["data"]["ctrl"] for e in edges} == {"c", "u"}
    payload = json.loads(ig.to_json())
    assert payload == ig.elements
    assert "cytoscape" in ig.html and "ud-data" in ig.html and "Search states" in ig.html
    assert ig._repr_html_().startswith("<iframe srcdoc=")
    assert "cdn.jsdelivr.net" in nb.interactive_graph(sup, cdn=True).html


def test_interactive_graph_limits_and_scales():
    with pytest.raises(ValueError):
        nb.interactive_graph(_chain(60), max_nodes=50)
    ig = nb.interactive_graph(_chain(3000))
    xs = [e["position"]["x"] for e in ig.elements if e["group"] == "nodes"]
    ys = [e["position"]["y"] for e in ig.elements if e["group"] == "nodes"]
    assert len(xs) == 3001  # states + the hidden initial-arrow source


# --- optional dependencies ----------------------------------------------------------------
def test_core_import_does_not_load_optional_packages():
    code = ("import sys\n"
            "for m in ('ipywidgets', 'matplotlib', 'graphviz'): sys.modules[m] = None\n"
            "import ultrades.notebook as nb\n"
            "assert 'matplotlib.pyplot' not in sys.modules\n"
            "try:\n"
            "    nb.plot_gantt(None, [])\n"
            "except nb.MissingDependencyError as exc:\n"
            "    assert 'ultrades-python[notebook]' in str(exc), exc\n"
            "else:\n"
            "    raise SystemExit('no error')\n"
            "print('ok')\n")
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.getcwd()] + sys.path))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"


def test_missing_ipywidgets_message(monkeypatch):
    monkeypatch.setitem(sys.modules, "ipywidgets", None)
    with pytest.raises(nb.MissingDependencyError, match=r"ultrades-python\[notebook\]"):
        nb.simulate(_triangle())


def test_python_engine_scales_to_thousands_of_states():
    import time

    g = _graph.graph_of(_chain(2000))
    start = time.perf_counter()
    svg, used = _render.render_svg(g, engine="python")
    assert used == "python" and svg.count('class="node"') == 2000
    assert time.perf_counter() - start < 20


# --- disablement stubs and the 30-state limit ------------------------------------------------
def test_default_static_limit_is_30_states():
    assert nb.DisplayOptions().max_states == 30
    assert nb.render(_chain(30)).svg is not None
    d = nb.render(_chain(31))
    assert d.svg is None and "interactive_graph" in d._repr_html_() and "30" in d._repr_html_()


def test_disabled_events_lists_alphabet_events_missing_in_each_state():
    plant, sup, _ = _small_factory()
    missing = _graph.disabled_events(sup)
    assert missing["I1|I2|E0"] == [e for e in [str(x) for x in sup.Events] if e != "a1"]
    classic = _graph.disabled_events(sup, plant)
    assert classic == {"I1|I2|E0": ["a2"], "W1|I2|E0": ["a2"], "I1|I2|E1": ["a1"], "I1|W2|E1": ["a1"]}
    # the plant itself: only events that are physically impossible there
    assert "a1" not in _graph.disabled_events(plant).get("I1|I2", [])


@pytest.mark.parametrize("engine", ENGINES)
def test_disablement_stubs_are_off_by_default_and_drawn_when_asked(engine):
    _, sup, _ = _small_factory()
    plain = nb.render(sup, engine=engine)
    assert plain.disabled is False and "__dis_" not in plain.dot and 'class="stub"' not in plain.svg
    on = nb.render(sup, engine=engine, disabled=True)
    assert on.disabled is True
    if engine == "graphviz":
        assert on.dot.count("__dis_") >= 6 and "style=dashed" in on.dot
    else:
        assert on.svg.count('class="stub"') == 6
    assert _render.Style.stub in on.svg
    assert "not defined in the state" in on._repr_html_()
    assert "__dis_" in nb.to_dot(sup, disabled=True) or engine == "python"
    assert _render.Style.stub in nb.to_svg(sup, engine=engine, disabled=True)


@pytest.mark.parametrize("engine", ENGINES)
def test_plant_argument_restricts_stubs_to_supervisor_disablement(engine):
    plant, sup, _ = _small_factory()
    d = nb.render(sup, engine=engine, plant=plant)
    assert d.disabled is True
    assert "enabled in the plant but disabled here" in d._repr_html_()
    if engine == "graphviz":
        assert d.dot.count("[constraint=false") == 4
    else:
        assert d.svg.count('class="stub"') == 4
    assert nb.render(sup, engine=engine, plant=plant, disabled=False).disabled is False


def test_show_disabled_option_switches_plain_display():
    _, sup, _ = _small_factory()
    try:
        nb.options.show_disabled = True
        assert nb.render(sup).disabled is True
    finally:
        nb.options.show_disabled = False
    assert nb.render(sup).disabled is False


@pytest.mark.parametrize("engine", ENGINES)
def test_simulator_supervisor_shows_disablement_stubs(engine):
    plant, sup, _ = _small_factory()
    sup_sim = nb.Simulator(sup)
    svg = sup_sim.svg(engine=engine, disabled=True, plant=plant)
    assert _render.Style.stub in svg
    for other in (sup_sim.svg(engine=engine), nb.Simulator(plant, sup).svg(engine=engine)):
        assert 'class="stub"' not in other and "__dis_" not in other and "not defined" not in other
