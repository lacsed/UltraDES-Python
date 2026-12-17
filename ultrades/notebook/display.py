"""Rich notebook display of automata, Petri nets and EFAs as static SVG.

Writing an automaton as the last expression of a notebook cell shows its
diagram. UltraDES-Python objects are the C# objects themselves (pythonnet
proxies), so instead of adding ``_repr_svg_`` methods to them this module
registers an IPython *mimebundle formatter* for their types
(:func:`enable_rich_display`, called automatically when the modules are
imported inside IPython). The formatter returns:

* ``image/svg+xml``: the diagram itself;
* ``text/html``: the same SVG inside a scrollable ``<div>`` with a caption
  (name, sizes and a legend), the representation Colab, JupyterLab, classic
  Notebook and VS Code prefer;
* ``text/plain``: the usual ``repr``.

None of these needs JavaScript or network access, so the drawing is stored in
the saved notebook and also appears on GitHub and nbviewer. Large models are
not laid out (that could take minutes and produce an unreadable picture):
above :attr:`DisplayOptions.max_states` vertices a summary is shown instead,
with a pointer to :func:`ultrades.notebook.interactive_graph`.

See :mod:`ultrades.notebook._render` for the rendering engines and
:mod:`ultrades.notebook._graph` for the drawing conventions [CL08].
"""
from __future__ import annotations

import html as _html
from typing import Any, Dict, Iterable, List, Optional

from ultrades.notebook import _graph
from ultrades.notebook._render import Style, render_svg
from ultrades.notebook._render import to_dot as _graph_to_dot

__all__ = ["DisplayOptions", "options", "Diagram", "render", "to_svg", "to_dot", "summary",
           "enable_rich_display", "disable_rich_display"]


class DisplayOptions:
    """Process-wide defaults for diagrams.

    Attributes
    ----------
    max_states:
        Largest number of vertices (states, locations, or places plus
        transitions) drawn automatically. Bigger models show a summary.
        ``None`` disables the guard.
    engine:
        ``"auto"`` (Graphviz when ``dot`` is installed, else the Python engine),
        ``"graphviz"`` or ``"python"``.
    """

    def __init__(self) -> None:
        self.max_states: Optional[int] = 150
        self.engine: str = "auto"


options = DisplayOptions()


def _legend(kind: str) -> str:
    if kind == "petri":
        return ""
    return (f' &middot; <span style="color:{Style.controllable}">&#8212; controllable</span>'
            f' &middot; <span style="color:{Style.uncontrollable}">- - - uncontrollable</span>')


def _caption(graph_kind: str, name: str, stats: Dict[str, Any]) -> str:
    if graph_kind == "petri":
        text = f"{stats['places']} places, {stats['transitions']} transitions, {stats['arcs']} arcs"
    elif graph_kind == "efa":
        text = f"{stats['locations']} locations, {stats['events']} events, {stats['transitions']} transitions"
    else:
        unc = stats.get("uncontrollable", 0)
        text = (f"{stats['states']} states, {stats['events']} events ({unc} uncontrollable), "
                f"{stats['transitions']} transitions, {stats['marked']} marked")
    title = f"<b>{_html.escape(name)}</b>: " if name else ""
    return title + text


_KIND_TITLE = {"automaton": "Automaton", "nfa": "Nondeterministic automaton", "petri": "Petri net",
               "efa": "Extended finite automaton", "efa_system": "EFA system"}


class Diagram:
    """A rendered diagram with rich representations for notebooks.

    Build it with :func:`render`. ``svg`` is ``None`` when the model was too
    large to draw (only the summary is shown then). Use :meth:`save` to write
    the SVG to a file.
    """

    def __init__(self, svg: Optional[str], caption: str, engine: Optional[str], dot: Optional[str] = None,
                 summary_html: Optional[str] = None, text: str = "") -> None:
        self.svg = svg
        self.caption = caption
        self.engine = engine
        self.dot = dot
        self.summary_html = summary_html
        self._text = text

    def _repr_svg_(self) -> Optional[str]:
        return self.svg

    def _repr_html_(self) -> str:
        if self.svg is None:
            return self.summary_html or ""
        return ('<div class="ultrades-diagram" style="max-width:100%;overflow:auto">' + self.svg +
                '<div style="font:12px Helvetica,Arial,sans-serif;color:#555;margin-top:2px">' +
                self.caption + "</div></div>")

    def _repr_mimebundle_(self, include=None, exclude=None) -> Dict[str, str]:
        data = {"text/html": self._repr_html_(), "text/plain": self._text or repr(self)}
        if self.svg is not None:
            data["image/svg+xml"] = self.svg
        if include:
            data = {k: v for k, v in data.items() if k in include}
        if exclude:
            data = {k: v for k, v in data.items() if k not in exclude}
        return data

    def save(self, path: str) -> None:
        """Write the SVG (or, for summaries, the HTML) to ``path``."""

        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.svg if self.svg is not None else (self.summary_html or ""))

    def __repr__(self) -> str:
        state = "summary" if self.svg is None else f"svg, {self.engine}"
        return f"<Diagram ({state})>"


def summary(obj: Any, hint: bool = True) -> str:
    """HTML table with the sizes of ``obj`` (used for models over the size guard)."""

    kind = _graph.kind_of(obj)
    rows: List[tuple] = []
    name = str(getattr(obj, "Name", "") or "")
    if kind in ("automaton", "nfa"):
        rows.append(("States", int(obj.Size) if hasattr(obj, "Size") else sum(1 for _ in obj.States)))
        events = list(obj.Events)
        rows.append(("Events", len(events)))
        rows.append(("Uncontrollable events", sum(1 for e in events if not _graph.event_is_controllable(e))))
        try:
            rows.append(("Marked states", sum(1 for _ in obj.MarkedStates)))
        except Exception:  # pragma: no cover
            pass
    elif kind == "petri":
        rows += [("Places", sum(1 for _ in obj.Places)), ("Transitions", sum(1 for _ in obj.Transitions))]
    elif kind == "efa":
        rows += [("Locations", len(list(obj.Locations))), ("Transitions", len(list(obj.Transitions)))]
    elif kind == "efa_system":
        rows += [("Automata", len(list(obj.Automata))), ("Variables", len(list(obj.Variables))),
                 ("Events", len(list(obj.Events)))]
    body = "".join(f"<tr><td style='text-align:left;padding-right:12px'>{_html.escape(k)}</td>"
                   f"<td style='text-align:right'>{v}</td></tr>" for k, v in rows)
    title = _KIND_TITLE.get(kind or "", type(obj).__name__)
    head = f"<b>{title}{(' ' + _html.escape(name)) if name else ''}</b>"
    tip = ""
    if hint:
        tip = ("<div style='color:#666;margin-top:4px'>Too large to draw as a static diagram "
               f"(display limit: {options.max_states} vertices). Use "
               "<code>ultrades.notebook.interactive_graph(G)</code> to explore it, or "
               "<code>ultrades.notebook.render(G, max_states=None)</code> to force the drawing.</div>")
    return (f"<div class='ultrades-summary' style='font:13px Helvetica,Arial,sans-serif'>{head}"
            f"<table style='margin-top:4px'>{body}</table>{tip}</div>")


def _render_efa_system(system: Any, engine: Optional[str], max_states: Optional[int]) -> Diagram:
    blocks = []
    for role, automata in (("plant", system.Plants), ("specification", system.Specifications)):
        for a in automata:
            d = render(a, engine=engine, max_states=max_states)
            blocks.append(f"<div style='display:inline-block;vertical-align:top;margin:0 18px 12px 0'>"
                          f"<div style='font:12px Helvetica,Arial,sans-serif;color:#555'>{role}</div>"
                          f"{d._repr_html_()}</div>")
    variables = []
    for v in system.Variables:
        variables.append(_html.escape(str(getattr(v, "Name", v))) +
                         f" &isin; [{getattr(v, 'Lower', '?')}, {getattr(v, 'Upper', '?')}], "
                         f"initial {getattr(v, 'InitialValue', '?')}")
    var_html = ("<div style='font:12px Helvetica,Arial,sans-serif;color:#555'>Variables: " +
                "; ".join(variables) + "</div>") if variables else ""
    page = "<div class='ultrades-efa-system'>" + "".join(blocks) + var_html + "</div>"
    return Diagram(None, "", engine, summary_html=page, text=f"<EfaSystem with {len(blocks)} automata>")


def render(obj: Any, engine: Optional[str] = None, max_states: Any = "default", marking: Any = None,
           highlight: Iterable[Any] = ()) -> Diagram:
    """Draw an automaton, NFA, Petri net, EFA or EFA system.

    Parameters
    ----------
    obj:
        ``DeterministicFiniteAutomaton``, ``NondeterministicFiniteAutomaton``,
        ``PetriNet``, ``ExtendedFiniteAutomaton`` or ``EfaSystem``.
    engine:
        ``"auto"`` (default), ``"graphviz"`` or ``"python"``; see
        :mod:`ultrades.notebook._render`.
    max_states:
        Size guard; defaults to :attr:`options.max_states`. ``None`` always draws.
    marking:
        Petri nets only: a ``Marking`` or ``{place: tokens}`` shown as token counts.
    highlight:
        States, locations or places (objects or names) to fill in yellow.

    Returns
    -------
    Diagram
        Shown by the notebook when it is the last expression of a cell.

    Conventions [CL08, Section 2.2.2]: initial state with an entering arrow,
    marked states as double circles, controllable events as solid edges and
    uncontrollable events as dashed edges [WC19].
    """

    if max_states == "default":
        max_states = options.max_states
    engine = engine or options.engine
    kind = _graph.kind_of(obj)
    if kind is None:
        raise TypeError(f"Cannot draw objects of type {type(obj).__name__}")
    if kind == "efa_system":
        return _render_efa_system(obj, engine, max_states)
    size = _graph.size_of(obj)
    text = _plain_repr(obj)
    if max_states is not None and size > max_states:
        return Diagram(None, "", None, summary_html=summary(obj), text=text)
    graph = _graph.graph_of(obj, marking=marking)
    wanted = {str(h) for h in highlight}
    ids = [n.id for n in graph.nodes if n.label in wanted]
    svg, used = render_svg(graph, engine=engine, highlight=ids)
    caption = _caption(graph.kind, graph.name, graph.stats) + _legend(graph.kind)
    return Diagram(svg, caption, used, dot=_graph_to_dot(graph, ids), text=text)


def to_svg(obj: Any, engine: Optional[str] = None, marking: Any = None) -> str:
    """SVG text of ``obj`` (no size guard); see :func:`render`."""

    svg = render(obj, engine=engine, max_states=None, marking=marking).svg
    if svg is None:
        raise TypeError(f"No single SVG for {type(obj).__name__}; use render() instead")
    return svg


def to_dot(obj: Any, marking: Any = None) -> str:
    """Graphviz DOT text of ``obj`` with the UltraDES-Python conventions (left to right).

    For automata the C# property ``ToDotCode`` gives the library's own,
    unstyled DOT; this function adds the initial arrow, controllability styling
    and a left-to-right layout.
    """

    return _graph_to_dot(_graph.graph_of(obj, marking=marking))


def _plain_repr(obj: Any) -> str:
    kind = _graph.kind_of(obj)
    name = str(getattr(obj, "Name", "") or "")
    try:
        size = _graph.size_of(obj)
    except Exception:  # pragma: no cover
        size = "?"
    unit = {"petri": "nodes", "efa": "locations"}.get(kind or "", "states")
    return f"<{type(obj).__name__} {name!r} with {size} {unit}>" if name else f"<{type(obj).__name__} with {size} {unit}>"


# ---------------------------------------------------------------------------
# IPython integration
# ---------------------------------------------------------------------------

_REGISTERED: List[type] = []


def _mimebundle_printer(obj: Any):
    try:
        return render(obj)._repr_mimebundle_(), {}
    except Exception:  # never break the cell output; fall back to the plain repr
        return None


def _known_types() -> List[type]:
    found = []
    for module, names in (("UltraDES", ("DeterministicFiniteAutomaton", "NondeterministicFiniteAutomaton",
                                        "NonDeterministicFiniteAutomaton")),
                          ("UltraDES.PetriNets", ("PetriNet",)),
                          ("UltraDES.Efa", ("ExtendedFiniteAutomaton", "EfaSystem"))):
        try:
            mod = __import__(module, fromlist=list(names))
        except Exception:
            continue
        for name in names:
            cls = getattr(mod, name, None)
            if isinstance(cls, type):
                found.append(cls)
    return found


def enable_rich_display(types: Optional[Iterable[type]] = None) -> bool:
    """Show automata, Petri nets and EFAs as diagrams in the running IPython.

    Called automatically when :mod:`ultrades.automata`, :mod:`ultrades.petrinets`
    or :mod:`ultrades.efa` is imported inside IPython (set the environment
    variable ``ULTRADES_RICH_DISPLAY=0`` to opt out). Returns ``False`` outside
    IPython.
    """

    try:
        from IPython import get_ipython
    except ImportError:  # pragma: no cover - IPython is a core dependency
        return False
    ip = get_ipython()
    if ip is None:
        return False
    formatter = ip.display_formatter.mimebundle_formatter
    for cls in (list(types) if types is not None else _known_types()):
        formatter.for_type(cls, _mimebundle_printer)
        if cls not in _REGISTERED:
            _REGISTERED.append(cls)
    return True


def disable_rich_display() -> None:
    """Undo :func:`enable_rich_display` (objects print as plain text again)."""

    try:
        from IPython import get_ipython
    except ImportError:  # pragma: no cover
        return
    ip = get_ipython()
    if ip is None:
        return
    formatter = ip.display_formatter.mimebundle_formatter
    for cls in list(_REGISTERED):
        try:
            formatter.pop(cls)
        except KeyError:
            pass
        _REGISTERED.remove(cls)


def _auto_register(*types: type) -> None:
    """Hook used by the UltraDES-Python modules at import time."""

    import os

    if os.environ.get("ULTRADES_RICH_DISPLAY", "1").strip().lower() in ("0", "false", "no", "off"):
        return
    try:
        enable_rich_display([t for t in types if isinstance(t, type)])
    except Exception:  # pragma: no cover - display must never break imports
        pass
