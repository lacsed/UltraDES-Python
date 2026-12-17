"""Step-by-step simulation of automata, with an optional supervisor.

:class:`Simulator` is the engine: it keeps the current state, the generated
string (the *word*) and the trajectory, and can be driven from code, so it is
usable (and tested) without a notebook. :func:`simulate` wraps it in an
ipywidgets interface with one button per event enabled in the current state,
and :func:`play` turns a given event sequence into a self-contained animation.

Semantics
---------
The automaton ``G = (Q, Σ, δ, q0, Qm)`` is deterministic, so an event ``σ`` is
enabled in state ``q`` when ``δ(q, σ)`` is defined [CL08, Section 2.2]. Running
the word ``s = σ1 σ2 ... σn`` visits ``q0, δ(q0, σ1), ..., δ(q0, s)``.

With a supervisor ``S`` the simulation follows the closed-loop system ``S/G``,
implemented as the synchronous composition ``G || S`` [RW87], [CL08, Section
3.4]: an event that ``S`` does not know (outside its alphabet) is never
restricted and leaves ``S`` in place; an event of ``S``'s alphabet that is enabled
in ``G`` but not in the current state of ``S`` is *disabled by the supervisor*.
For a supervisor computed by :func:`ultrades.automata.monolithic_supervisor`
only controllable events are ever disabled; an uncontrollable event in
:meth:`Simulator.disabled_events` therefore signals that ``S`` is not
controllable with respect to ``G`` (see :meth:`Simulator.uncontrollable_disabled`).

References
----------
[CL08] C. G. Cassandras and S. Lafortune, *Introduction to Discrete Event
    Systems*, 2nd ed. Springer, 2008.
[RW87] P. J. Ramadge and W. M. Wonham, "Supervisory control of a class of
    discrete event processes", *SIAM J. Control Optim.* 25(1):206-230, 1987.
"""
from __future__ import annotations

import html as _html
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ultrades.notebook import _graph
from ultrades.notebook._graph import Edge, Graph, Node, event_is_controllable
from ultrades.notebook._render import edge_key, render_svg
from ultrades.notebook._requirements import require

__all__ = ["Simulator", "simulate", "play", "trajectory", "Animation"]


def _limit(max_states: Any) -> Optional[int]:
    """Resolve ``"default"`` to :attr:`ultrades.notebook.options.max_states`."""

    if max_states == "default":
        from ultrades.notebook.display import options
        return options.max_states
    return max_states


class _Machine:
    """Transition table of a DFA read once from the C# object."""

    def __init__(self, G: Any) -> None:
        if _graph.kind_of(G) != "automaton":
            raise TypeError("The simulator needs a DeterministicFiniteAutomaton")
        self.automaton = G
        self.delta: Dict[str, Dict[str, Tuple[Any, Any]]] = {}
        self.states: Dict[str, Any] = {}
        for s in G.States:
            self.states[str(s)] = s
            self.delta.setdefault(str(s), {})
        for t in G.Transitions:
            self.delta.setdefault(str(t.Origin), {})[str(t.Trigger)] = (t.Trigger, t.Destination)
        self.events = {str(e): e for e in G.Events}
        self.initial = G.InitialState

    def enabled(self, state: Any) -> Dict[str, Tuple[Any, Any]]:
        return self.delta.get(str(state), {})


def _event_name(event: Any) -> str:
    return event if isinstance(event, str) else str(getattr(event, "_to_csharp", lambda: event)())


class Simulator:
    """Interactive execution of a deterministic automaton (optionally under a supervisor).

    Parameters
    ----------
    G:
        The plant, a ``DeterministicFiniteAutomaton``.
    supervisor:
        Optional supervisor ``S`` (also a ``DeterministicFiniteAutomaton``); the
        simulation then follows ``G || S`` (see the module documentation).

    Examples
    --------
    >>> sim = Simulator(G, supervisor=S)        # doctest: +SKIP
    >>> [str(e) for e in sim.enabled_events()]   # doctest: +SKIP
    >>> sim.step("a1"); sim.word                  # doctest: +SKIP
    """

    def __init__(self, G: Any, supervisor: Any = None) -> None:
        self.plant = _Machine(G)
        self.supervisor = _Machine(supervisor) if supervisor is not None else None
        self._sup_alphabet = set(self.supervisor.events) if self.supervisor else set()
        self.reset()

    # -- state -------------------------------------------------------------
    def reset(self) -> None:
        """Go back to the initial state with the empty word."""

        start_s = self.supervisor.initial if self.supervisor else None
        self._path: List[Tuple[Optional[Any], Any, Any]] = [(None, self.plant.initial, start_s)]

    @property
    def state(self) -> Any:
        """Current state of the plant (a C# state)."""

        return self._path[-1][1]

    @property
    def supervisor_state(self) -> Any:
        """Current state of the supervisor, or ``None`` without supervisor."""

        return self._path[-1][2]

    @property
    def word(self) -> List[str]:
        """Names of the events executed so far."""

        return [str(e) for e, _, _ in self._path[1:]]

    @property
    def states(self) -> List[Any]:
        """Plant states visited, from the initial state to the current one."""

        return [q for _, q, _ in self._path]

    @property
    def history(self) -> List[Dict[str, Any]]:
        """One record per step: ``step``, ``event``, ``state`` and ``supervisor_state`` (names)."""

        return [{"step": k, "event": None if e is None else str(e), "state": str(q),
                 "supervisor_state": None if s is None else str(s)}
                for k, (e, q, s) in enumerate(self._path)]

    def is_marked(self) -> bool:
        """Whether the current plant state is marked."""

        return bool(getattr(self.state, "IsMarked", False))

    # -- events ------------------------------------------------------------
    def enabled_events(self) -> List[Any]:
        """Events defined in the current plant state (sorted by name)."""

        table = self.plant.enabled(self.state)
        return [table[name][0] for name in sorted(table)]

    def disabled_events(self) -> List[Any]:
        """Events enabled in the plant that the supervisor disables now."""

        if self.supervisor is None:
            return []
        sup = self.supervisor.enabled(self.supervisor_state)
        return [e for e in self.enabled_events() if str(e) in self._sup_alphabet and str(e) not in sup]

    def allowed_events(self) -> List[Any]:
        """Events that can be executed now (enabled and not disabled)."""

        disabled = {str(e) for e in self.disabled_events()}
        return [e for e in self.enabled_events() if str(e) not in disabled]

    def uncontrollable_disabled(self) -> List[Any]:
        """Uncontrollable events disabled now (a controllability violation)."""

        return [e for e in self.disabled_events() if not event_is_controllable(e)]

    def step(self, event: Any) -> Any:
        """Execute ``event`` (object or name) and return the new plant state.

        Raises ``ValueError`` if the event is not enabled in the plant or is
        disabled by the supervisor.
        """

        name = _event_name(event)
        table = self.plant.enabled(self.state)
        if name not in table:
            raise ValueError(f"Event '{name}' is not enabled in state '{self.state}'")
        ev, nxt = table[name]
        nxt_s = self.supervisor_state
        if self.supervisor is not None and name in self._sup_alphabet:
            sup = self.supervisor.enabled(nxt_s)
            if name not in sup:
                raise ValueError(f"Event '{name}' is disabled by the supervisor in state '{nxt_s}'")
            nxt_s = sup[name][1]
        self._path.append((ev, nxt, nxt_s))
        return nxt

    def back(self) -> bool:
        """Undo the last step; returns ``False`` when already at the initial state."""

        if len(self._path) <= 1:
            return False
        self._path.pop()
        return True

    def run(self, word: Iterable[Any]) -> List[Any]:
        """Execute each event of ``word`` in turn; returns the visited states."""

        for event in word:
            self.step(event)
        return self.states

    # -- drawing -----------------------------------------------------------
    def _edge_states(self, graph: Graph, node_id: str) -> Dict[Tuple[str, str, Optional[bool]], str]:
        disabled = {str(e) for e in self.disabled_events()}
        states = {}
        for e in graph.edges:
            if e.source == node_id:
                names = [str(x) for x in e.events]
                states[edge_key(e)] = "disabled" if names and all(n in disabled for n in names) else "enabled"
        return states

    def local_graph(self) -> Graph:
        """The current state and its successors (used for automata over the size guard)."""

        cur = self.state
        nodes = {str(cur): Node("q0", str(cur), "state", bool(getattr(cur, "IsMarked", False)),
                                str(cur) == str(self.plant.initial), key=cur)}
        triples = []
        for name, (ev, nxt) in sorted(self.plant.enabled(cur).items()):
            if str(nxt) not in nodes:
                nodes[str(nxt)] = Node(f"q{len(nodes)}", str(nxt), "state", bool(getattr(nxt, "IsMarked", False)),
                                       str(nxt) == str(self.plant.initial), key=nxt)
            triples.append((nodes[str(cur)].id, nodes[str(nxt)].id, name, event_is_controllable(ev), ev))
        return Graph(str(self.plant.automaton.Name), "automaton", list(nodes.values()),
                     _graph._merge_edges(triples), {})

    def svg(self, graph: Optional[Graph] = None, engine: Optional[str] = None, max_states: Any = "default",
            disabled: Optional[bool] = None, plant: Any = None) -> str:
        """SVG of the plant with the current state highlighted and its outgoing edges in bold.

        Edges whose events are all disabled by the supervisor are grey and dotted.
        Over ``max_states`` states only :meth:`local_graph` is drawn.
        ``disabled=True`` adds the disablement stubs (red dashed arrows pointing up,
        labelled with the events not defined in each state); with ``plant`` the
        stubs only show events enabled in the paired plant state. See
        :func:`ultrades.notebook.render`.
        """

        max_states = _limit(max_states)
        if graph is None:
            if max_states is not None and len(self.plant.states) > max_states:
                graph = self.local_graph()
            else:
                graph = _graph.graph_of(self.plant.automaton)
        node = next((n for n in graph.nodes if n.label == str(self.state)), None)
        stubs = None
        if disabled is None:
            disabled = plant is not None
        if disabled and graph.kind in ("automaton", "nfa"):
            by_name = _graph.disabled_events(self.plant.automaton, plant)
            stubs = {n.id: by_name[n.label] for n in graph.nodes if n.label in by_name}
        if node is None:
            return render_svg(graph, engine=engine, stubs=stubs)[0]
        return render_svg(graph, engine=engine, highlight=[node.id], edge_states=self._edge_states(graph, node.id),
                          stubs=stubs)[0]


def trajectory(G: Any, word: Iterable[Any], supervisor: Any = None) -> List[Dict[str, Any]]:
    """Run ``word`` on ``G`` (under ``supervisor``) and return :attr:`Simulator.history`."""

    sim = Simulator(G, supervisor)
    sim.run(word)
    return sim.history


# ---------------------------------------------------------------------------
# ipywidgets front end
# ---------------------------------------------------------------------------

def simulate(G: Any, supervisor: Any = None, engine: Optional[str] = None, max_states: Any = "default",
             show_supervisor: bool = False, show_disabled: bool = True) -> Any:
    """Interactive simulator widget (needs ``ipywidgets``, from ``ultrades-python[notebook]``).

    Shows the plant with the current state highlighted, one button per event
    enabled in that state (blue: controllable, orange: uncontrollable; red and
    inactive: disabled by the supervisor), the generated word, and *Back* and
    *Reset* buttons. With ``show_supervisor=True`` the supervisor is drawn too,
    with its own current state highlighted and, unless ``show_disabled=False``,
    with disablement stubs: red dashed arrows pointing up from each supervisor
    state, labelled with the events that the plant enables there but the
    supervisor does not (the supervisor disablement).

    Returns the ``ipywidgets.VBox``; its ``simulator`` attribute is the
    underlying :class:`Simulator` and ``refresh()`` redraws it after
    programmatic steps.
    """

    widgets = require("ipywidgets", "simulate")
    max_states = _limit(max_states)
    sim = Simulator(G, supervisor)
    full = None if (max_states is not None and len(sim.plant.states) > max_states) else _graph.graph_of(G)
    sup_graph = None
    sup_sim = None
    if show_supervisor and supervisor is not None:
        if max_states is None or len(sim.supervisor.states) <= max_states:
            sup_graph = _graph.graph_of(supervisor)
        sup_sim = Simulator(supervisor)
    diagram = widgets.HTML()
    sup_diagram = widgets.HTML()
    status = widgets.HTML()
    buttons = widgets.HBox(layout=widgets.Layout(flex_flow="row wrap"))
    back = widgets.Button(description="◀ Back", layout=widgets.Layout(width="90px"))
    reset = widgets.Button(description="↺ Reset", layout=widgets.Layout(width="90px"))

    def wrap(svg: str) -> str:
        return f'<div style="max-width:100%;overflow:auto">{svg}</div>'

    def refresh(*_: Any) -> None:
        diagram.value = wrap(sim.svg(full, engine=engine, max_states=max_states))
        if sup_sim is not None:
            sup_sim._path = [(e, s, None) for e, _, s in sim._path]
            sup_diagram.value = ("<div style='font:12px sans-serif;color:#555'>Supervisor</div>" +
                                 (wrap(sup_sim.svg(sup_graph, engine=engine, max_states=max_states,
                                                   disabled=show_disabled, plant=G if show_disabled else None))))
        disabled = {str(e) for e in sim.disabled_events()}
        row = []
        for ev in sim.enabled_events():
            name = str(ev)
            ctrl = event_is_controllable(ev)
            b = widgets.Button(description=name, tooltip=("controllable" if ctrl else "uncontrollable") +
                               (", disabled by the supervisor" if name in disabled else ""),
                               button_style="danger" if name in disabled else ("primary" if ctrl else "warning"),
                               disabled=name in disabled, layout=widgets.Layout(width="auto"))
            b.on_click(lambda _b, n=name: (sim.step(n), refresh()))
            row.append(b)
        buttons.children = row
        word = _html.escape(" ".join(sim.word)) or "&epsilon; (empty word)"
        marked = " (marked)" if sim.is_marked() else ""
        sup = f" &middot; supervisor state <b>{_html.escape(str(sim.supervisor_state))}</b>" if sim.supervisor else ""
        note = "" if row else " &middot; <i>no event enabled (deadlock)</i>"
        if disabled:
            note += f" &middot; disabled by the supervisor: {_html.escape(', '.join(sorted(disabled)))}"
        status.value = (f"<div style='font:13px sans-serif'>State <b>{_html.escape(str(sim.state))}</b>{marked}{sup}"
                        f"{note}<br>Word: <code>{word}</code></div>")
        back.disabled = len(sim.word) == 0

    back.on_click(lambda _b: (sim.back(), refresh()))
    reset.on_click(lambda _b: (sim.reset(), refresh()))
    refresh()
    parts = [diagram] + ([sup_diagram] if sup_sim is not None else []) + [status, buttons, widgets.HBox([back, reset])]
    box = widgets.VBox(parts)
    box.simulator = sim
    box.refresh = refresh
    return box


# ---------------------------------------------------------------------------
# Self-contained animation
# ---------------------------------------------------------------------------

_SIZE = re.compile(r'<svg[^>]*?width="([\d.]+)(pt|px)?"[^>]*?height="([\d.]+)(pt|px)?"', re.S)


def _svg_height_px(svg: str) -> float:
    m = _SIZE.search(svg)
    if not m:
        return 300.0
    h = float(m.group(3))
    return h * (4 / 3 if (m.group(4) or "pt") == "pt" else 1)


class Animation:
    """A step-by-step animation of a run, playable without a kernel.

    All frames are pre-rendered SVGs embedded in one HTML document with
    play/pause, step and slider controls, so the animation keeps working in
    the saved notebook and in exported HTML. ``frames``, ``events`` and
    ``states`` hold the data; ``html`` is the standalone document.
    """

    def __init__(self, frames: List[str], events: List[Optional[str]], states: List[str], title: str,
                 interval_ms: int) -> None:
        self.frames = frames
        self.events = events
        self.states = states
        self.title = title
        self.interval_ms = interval_ms
        self.html = self._document()

    def _document(self) -> str:
        data = json.dumps({"frames": self.frames, "events": self.events, "states": self.states,
                           "interval": self.interval_ms}).replace("</", "<\\/")
        return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
                "body{font:13px Helvetica,Arial,sans-serif;margin:4px}button{margin-right:4px}"
                "#frame{overflow:auto}</style></head><body>"
                f"<div><b>{_html.escape(self.title)}</b></div><div id='frame'></div>"
                "<div><button id='first'>&#9198;</button><button id='prev'>&#9664;</button>"
                "<button id='play'>&#9654; Play</button><button id='next'>&#9654;|</button>"
                "<input id='slider' type='range' min='0' value='0' style='width:200px;vertical-align:middle'>"
                " <span id='info'></span></div>"
                f"<script type='application/json' id='data'>{data}</script><script>"
                "var D=JSON.parse(document.getElementById('data').textContent),k=0,timer=null;"
                "var s=document.getElementById('slider');s.max=D.frames.length-1;"
                "function show(i){k=Math.max(0,Math.min(D.frames.length-1,i));s.value=k;"
                "document.getElementById('frame').innerHTML=D.frames[k];"
                "var w=D.events.slice(1,k+1).join(' ')||'\u03b5';"
                "document.getElementById('info').textContent='step '+k+'/'+(D.frames.length-1)+"
                "' \u00b7 state '+D.states[k]+' \u00b7 word: '+w;}"
                "function stop(){if(timer){clearInterval(timer);timer=null;}"
                "document.getElementById('play').innerHTML='&#9654; Play';}"
                "document.getElementById('play').onclick=function(){if(timer){stop();return;}"
                "if(k>=D.frames.length-1)show(0);this.innerHTML='&#10074;&#10074; Pause';"
                "timer=setInterval(function(){if(k>=D.frames.length-1){stop();}else{show(k+1);}},D.interval);};"
                "document.getElementById('first').onclick=function(){stop();show(0);};"
                "document.getElementById('prev').onclick=function(){stop();show(k-1);};"
                "document.getElementById('next').onclick=function(){stop();show(k+1);};"
                "s.oninput=function(){stop();show(parseInt(this.value));};show(0);"
                "</script></body></html>")

    def _repr_html_(self) -> str:
        height = int(max(_svg_height_px(f) for f in self.frames) + 80) if self.frames else 120
        return (f'<iframe srcdoc="{_html.escape(self.html, quote=True)}" style="width:100%;height:{height}px;'
                f'border:none" sandbox="allow-scripts"></iframe>')

    def save(self, path: str) -> None:
        """Write the standalone HTML document to ``path``."""

        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.html)

    def __len__(self) -> int:
        return len(self.frames)

    def __repr__(self) -> str:
        return f"<Animation {self.title!r}: {len(self.frames)} frames>"


def play(G: Any, word: Iterable[Any], supervisor: Any = None, interval_ms: int = 900, engine: Optional[str] = None,
         max_states: Any = "default", max_frames: int = 300) -> Animation:
    """Animate the run of ``word`` on ``G`` (no ipywidgets needed).

    Frame ``k`` shows the plant with the state reached after the first ``k``
    events highlighted (frame 0 is the initial state). Raises ``ValueError`` if
    an event is not enabled (or is disabled by ``supervisor``) on the way.
    """

    sim = Simulator(G, supervisor)
    max_states = _limit(max_states)
    word = list(word)
    if len(word) + 1 > max_frames:
        raise ValueError(f"The word has {len(word)} events; at most {max_frames - 1} can be animated")
    graph = None if (max_states is not None and len(sim.plant.states) > max_states) else _graph.graph_of(G)
    frames = [sim.svg(graph, engine=engine, max_states=max_states)]
    for event in word:
        sim.step(event)
        frames.append(sim.svg(graph, engine=engine, max_states=max_states))
    events = [None] + sim.word
    states = [str(q) for q in sim.states]
    title = f"Run of {G.Name}" + (f" under {supervisor.Name}" if supervisor is not None else "")
    return Animation(frames, events, states, title, int(interval_ms))
