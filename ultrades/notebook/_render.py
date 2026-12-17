"""Static SVG rendering of automata, Petri nets and EFAs.

Two engines produce the same drawing conventions (see :mod:`ultrades.notebook._graph`):

``"graphviz"``
    The DOT text built by :func:`to_dot` is laid out by Graphviz ``dot`` [GKNV93]
    (the hierarchical, Sugiyama-style layout) through the ``graphviz`` Python
    package when it is installed, or by calling the ``dot`` executable directly.
    This is the best-looking option and is used whenever ``dot`` is on ``PATH``
    (it is preinstalled on Google Colab).

``"python"``
    A dependency-free fallback written here: nodes are ranked left to right by
    breadth-first distance from the initial state(s), the order inside each rank
    is improved with a few barycenter sweeps [STT81], and edges are drawn as
    quadratic Bézier curves. It needs no binary and no network, so it works in
    any notebook, offline, and on any operating system.

Both engines return plain SVG text, so the drawing is stored inside the saved
``.ipynb`` and is shown by Colab, JupyterLab, classic Notebook, VS Code and
GitHub without running JavaScript. The JavaScript-based alternatives
(``@viz-js/viz``, the WebAssembly build of Graphviz) were not chosen because
they render in the browser: the output would need the script to run again on
every page, would not appear in GitHub or nbviewer previews, and would need the
script embedded in every output or fetched from the network.

References
----------
[GKNV93] E. R. Gansner, E. Koutsofios, S. C. North and K.-P. Vo, "A technique
    for drawing directed graphs", *IEEE Trans. Software Eng.* 19(3):214-230, 1993.
[STT81] K. Sugiyama, S. Tagawa and M. Toda, "Methods for visual understanding
    of hierarchical system structures", *IEEE Trans. Syst., Man, Cybern.*
    11(2):109-125, 1981.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
from collections import deque
from typing import Dict, Iterable, List, Mapping, Optional, Set, Tuple
from xml.sax.saxutils import escape as _xml_escape

from ultrades.notebook._graph import Edge, Graph, Node

__all__ = ["to_dot", "render_svg", "graphviz_available", "layered_layout", "graphviz_positions", "Style"]

ENGINE_ENV_VAR = "ULTRADES_RENDER_ENGINE"


class Style:
    """Colors and sizes shared by every renderer (edit to restyle all diagrams)."""

    font = "Helvetica,Arial,sans-serif"
    font_size = 12
    controllable = "#1f4e8c"
    uncontrollable = "#b03a2e"
    neutral = "#333333"
    disabled = "#a0a0a0"
    stub = "#c0392b"  # disablement stubs (red dashed arrows pointing up)
    node_fill = "#ffffff"
    node_stroke = "#333333"
    highlight_fill = "#ffd966"
    highlight_stroke = "#b45f06"


EdgeKey = Tuple[str, str, Optional[bool]]


def edge_key(e: Edge) -> EdgeKey:
    """``(source, target, controllable)``, the key used by ``edge_states``."""

    return (e.source, e.target, e.controllable)


# ---------------------------------------------------------------------------
# DOT
# ---------------------------------------------------------------------------

def _dot_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _edge_colors(e: Edge, state: Optional[str]) -> Tuple[str, str, float]:
    if state == "disabled":
        return Style.disabled, "dotted", 1.2
    if e.controllable is None:
        color = Style.neutral
    else:
        color = Style.controllable if e.controllable else Style.uncontrollable
    style = "dashed" if e.controllable is False else "solid"
    return color, style, (2.4 if state == "enabled" else 1.0)


def to_dot(graph: Graph, highlight: Iterable[str] = (), edge_states: Optional[Mapping[EdgeKey, str]] = None,
           rankdir: str = "LR", stubs: Optional[Mapping[str, Iterable[str]]] = None) -> str:
    """DOT text of ``graph`` with the UltraDES-Python conventions.

    ``highlight`` lists node ids to fill (the simulator's current state);
    ``edge_states`` maps ``(source, target, controllable)`` to ``"enabled"`` (bold)
    or ``"disabled"`` (grey, dotted: an event the supervisor disables).
    `stubs` maps node ids to the labels of disablement stubs: short red dashed
    arrows pointing up from the state to an invisible point placed above it
    (`rank=same` with an invisible edge from the point down to the state).
    """

    highlight = set(highlight)
    edge_states = edge_states or {}
    out = [f'digraph "{_dot_escape(graph.name or graph.kind)}" {{',
           f"  rankdir={rankdir}; bgcolor=\"transparent\"; nodesep=0.35; ranksep=0.5;",
           f'  node [fontname="{Style.font}", fontsize={Style.font_size}, style=filled, '
           f'fillcolor="{Style.node_fill}", color="{Style.node_stroke}"];',
           f'  edge [fontname="{Style.font}", fontsize={Style.font_size - 1}, arrowsize=0.7];']
    for n in graph.nodes:
        fill = Style.highlight_fill if n.id in highlight else Style.node_fill
        stroke = Style.highlight_stroke if n.id in highlight else Style.node_stroke
        pen = 2.0 if n.id in highlight else 1.0
        if n.kind == "place":
            label = _dot_escape(n.tokens or "")
            out.append(f'  {n.id} [shape=circle, width=0.45, fixedsize=true, label="{label}", '
                       f'xlabel="{_dot_escape(n.label)}", fillcolor="{fill}", color="{stroke}", penwidth={pen}];')
        elif n.kind == "transition":
            out.append(f'  {n.id} [shape=box, width=0.1, height=0.45, fixedsize=true, label="", '
                       f'xlabel="{_dot_escape(n.label)}", fillcolor="#222222", color="#222222"];')
        else:
            shape = "circle" if len(n.label) <= 4 else "ellipse"
            rings = 2 if n.marked else 1
            out.append(f'  {n.id} [shape={shape}, peripheries={rings}, label="{_dot_escape(n.label)}", '
                       f'fillcolor="{fill}", color="{stroke}", penwidth={pen}];')
        if n.initial:
            out.append(f'  __init_{n.id} [shape=point, style=invis, width=0.01, label=""];')
            out.append(f'  __init_{n.id} -> {n.id} [color="{Style.neutral}", arrowsize=0.7];')
    for e in graph.edges:
        color, style, pen = _edge_colors(e, edge_states.get(edge_key(e)))
        label = "\\n".join(_dot_escape(x) for x in e.labels) if graph.kind == "efa" else _dot_escape(e.label)
        out.append(f'  {e.source} -> {e.target} [label="{label}", color="{color}", fontcolor="{color}", '
                   f'style={style}, penwidth={pen}];')
    loops = {e.source for e in graph.edges if e.source == e.target}
    for node_id, labels in (stubs or {}).items():
        labels = list(labels)
        if not labels:
            continue
        point = f"__dis_{node_id}"
        # A taller invisible point lifts the arrowhead above a self-loop drawn on top of the state.
        height = "0.9" if node_id in loops else "0.01"
        out.append(f'  {point} [shape=point, style=invis, width=0.01, height={height}, label=""];')
        out.append(f'  {{ rank=same; {point}; {node_id}; }}')
        out.append(f'  {point} -> {node_id} [style=invis];')
        out.append(f'  {node_id} -> {point} [constraint=false, color="{Style.stub}", fontcolor="{Style.stub}", '
                   f'style=dashed, arrowsize=0.6, label="{", ".join(_dot_escape(x) for x in labels)}"];')
    out.append("}")
    return "\n".join(out)


def graphviz_available() -> bool:
    """Whether the Graphviz ``dot`` executable can be found."""

    return shutil.which("dot") is not None


_XML_HEADER = re.compile(r"<\?xml[^>]*\?>|<!DOCTYPE[^>]*>|<!--.*?-->", re.S)


def _render_graphviz(dot: str, timeout: float = 60.0) -> str:
    try:
        import graphviz  # type: ignore

        svg = graphviz.Source(dot).pipe(format="svg", encoding="utf-8")
    except ImportError:
        proc = subprocess.run(["dot", "-Tsvg"], input=dot.encode("utf-8"), capture_output=True, timeout=timeout,
                              check=True)
        svg = proc.stdout.decode("utf-8")
    return _XML_HEADER.sub("", svg).strip()


# ---------------------------------------------------------------------------
# Pure-Python layered layout
# ---------------------------------------------------------------------------

_CHAR_W = 6.8


def _text_width(text: str, size: float = 12.0) -> float:
    return len(text) * _CHAR_W * size / 12.0


def node_size(n: Node) -> Tuple[float, float]:
    """Half-width and half-height of a node in the Python engine."""

    if n.kind == "place":
        return 16.0, 16.0
    if n.kind == "transition":
        return 4.0, 17.0
    rx = max(18.0, _text_width(n.label) / 2 + 10)
    ry = 18.0
    if n.marked:
        rx += 4
        ry += 4
    return rx, ry


def layers_of(graph: Graph, sweeps: int = 4) -> Tuple[List[List[str]], Dict[str, int]]:
    """Ranks of the layered layout: ``(layers, rank)``.

    Ranks are breadth-first distances from the initial nodes (then from any node
    not yet reached), and the order inside each rank is refined by alternating
    barycenter sweeps [STT81]. Runs in O(sweeps x (V + E)), so it stays fast for
    thousands of nodes.
    """

    ids = graph.node_ids()
    if not ids:
        return [], {}
    succ: Dict[str, List[str]] = {i: [] for i in ids}
    pred: Dict[str, List[str]] = {i: [] for i in ids}
    for e in graph.edges:
        if e.source != e.target:
            succ[e.source].append(e.target)
            pred[e.target].append(e.source)
    rank: Dict[str, int] = {}
    order: List[str] = []
    roots = graph.initial_ids() or ids[:1]
    if graph.kind == "petri":
        # Start from marked places, else from nodes without input arcs.
        marked = [n.id for n in graph.nodes if n.kind == "place" and n.tokens not in (None, "")]
        sources = [i for i in ids if not pred[i]]
        roots = marked or sources or ids[:1]
    for root in list(roots) + ids:
        if root in rank:
            continue
        rank[root] = 0
        queue = deque([root])
        while queue:
            u = queue.popleft()
            order.append(u)
            for v in succ[u]:
                if v not in rank:
                    rank[v] = rank[u] + 1
                    queue.append(v)
    layers: List[List[str]] = [[] for _ in range(max(rank.values()) + 1)]
    for u in order:
        layers[rank[u]].append(u)
    pos_index = {u: i for layer in layers for i, u in enumerate(layer)}
    for _ in range(sweeps):
        for neigh, rng in ((pred, range(1, len(layers))), (succ, range(len(layers) - 2, -1, -1))):
            for r in rng:
                layer = layers[r]
                keys = {}
                for u in layer:
                    vals = [pos_index[v] for v in neigh[u] if abs(rank[v] - r) == 1]
                    keys[u] = sum(vals) / len(vals) if vals else pos_index[u]
                layer.sort(key=keys.__getitem__)
                for i, u in enumerate(layer):
                    pos_index[u] = i
    return layers, rank


def layered_layout(graph: Graph, row_gap: Optional[float] = None) -> Dict[str, Tuple[float, float]]:
    """Left-to-right layered positions ``{node id: (x, y)}`` in pixels (see :func:`layers_of`)."""

    layers, rank = layers_of(graph)
    if not layers:
        return {}
    ids = graph.node_ids()
    nodes = {n.id: n for n in graph.nodes}
    label_len: Dict[int, float] = {}
    for e in graph.edges:
        r = rank[e.source]
        text = max(e.labels or [""], key=len) if graph.kind == "efa" else e.label
        label_len[r] = max(label_len.get(r, 0.0), _text_width(text))
    if row_gap is None:
        extra = 18 if graph.kind == "petri" else 0
        row_gap = max(2 * node_size(nodes[u])[1] for u in ids) + 40 + extra
    positions: Dict[str, Tuple[float, float]] = {}
    x = 0.0
    tallest = max(len(layer) for layer in layers)
    for r, layer in enumerate(layers):
        half = max(node_size(nodes[u])[0] for u in layer) if layer else 20.0
        x += half
        offset = (tallest - len(layer)) * row_gap / 2
        for i, u in enumerate(layer):
            positions[u] = (x, offset + i * row_gap)
        x += half + max(70.0, min(260.0, label_len.get(r, 0.0) + 40))
    return positions


def _clip(center: Tuple[float, float], size: Tuple[float, float], toward: Tuple[float, float], kind: str):
    cx, cy = center
    dx, dy = toward[0] - cx, toward[1] - cy
    dist = math.hypot(dx, dy) or 1.0
    dx, dy = dx / dist, dy / dist
    rx, ry = size
    if kind == "transition":
        t = min(rx / abs(dx) if dx else 1e9, ry / abs(dy) if dy else 1e9)
    else:
        t = 1.0 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * t, cy + dy * t


def _blocked(pos: Mapping[str, Tuple[float, float]], a: str, b: str) -> bool:
    """Whether a straight segment a-b passes close to another node."""

    (x0, y0), (x2, y2) = pos[a], pos[b]
    dx, dy = x2 - x0, y2 - y0
    length2 = dx * dx + dy * dy
    if length2 < 1:
        return True
    for w, (px, py) in pos.items():
        if w == a or w == b:
            continue
        t = ((px - x0) * dx + (py - y0) * dy) / length2
        if 0.05 < t < 0.95:
            qx, qy = x0 + t * dx, y0 + t * dy
            if (px - qx) ** 2 + (py - qy) ** 2 < 22 ** 2:
                return True
    return False


def _render_python(graph: Graph, highlight: Set[str], edge_states: Mapping[EdgeKey, str], uid: str,
                   stubs: Optional[Mapping[str, Iterable[str]]] = None) -> str:
    pos = layered_layout(graph)
    nodes = {n.id: n for n in graph.nodes}
    parts: List[str] = []
    xs: List[float] = []
    ys: List[float] = []
    check_blocking = len(pos) <= 400

    def extend(x: float, y: float, pad: float = 0.0):
        xs.extend((x - pad, x + pad))
        ys.extend((y - pad, y + pad))

    colors = {Style.controllable: "c", Style.uncontrollable: "u", Style.neutral: "n", Style.disabled: "d",
              Style.stub: "s"}
    defs = "".join(
        f'<marker id="{uid}-{tag}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        f'orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
        for color, tag in colors.items())
    loop_top: Dict[str, float] = {}
    pairs: Dict[Tuple[str, str], List[Edge]] = {}
    for e in graph.edges:
        pairs.setdefault((e.source, e.target), []).append(e)
    for e in graph.edges:
        state = edge_states.get(edge_key(e))
        color, style, pen = _edge_colors(e, state)
        dash = ' stroke-dasharray="6,4"' if style == "dashed" else (' stroke-dasharray="2,3"' if style == "dotted" else "")
        marker = f'url(#{uid}-{colors.get(color, "n")})'
        u, v = nodes[e.source], nodes[e.target]
        (x0, y0), (x2, y2) = pos[e.source], pos[e.target]
        su, sv = node_size(u), node_size(v)
        j = pairs[(e.source, e.target)].index(e)
        if e.source == e.target:
            lift = su[1] + 30 + 18 * j
            p0 = (x0 - 7, y0 - su[1] + 2)
            p1 = (x0 + 7, y0 - su[1] + 2)
            d = (f"M{p0[0]:.1f},{p0[1]:.1f} C{x0 - 26:.1f},{y0 - lift:.1f} {x0 + 26:.1f},{y0 - lift:.1f} "
                 f"{p1[0]:.1f},{p1[1]:.1f}")
            lx, ly = x0, y0 - lift + 2
            extend(x0, y0 - lift - 10, 30)
            loop_top[e.source] = min(loop_top.get(e.source, y0), y0 - lift - 8)
        else:
            reverse = (e.target, e.source) in pairs
            forward = x2 > x0 + 1
            blocked = check_blocking and _blocked(pos, e.source, e.target)
            base = 0.0
            if reverse or not forward or blocked:
                base = 22.0 + (16.0 if blocked else 0.0)
                if not forward or blocked:
                    base += 0.08 * abs(x2 - x0)  # nested arcs of different spans do not overlap
            offset = base + 22.0 * j
            mx, my = (x0 + x2) / 2, (y0 + y2) / 2
            dx, dy = x2 - x0, y2 - y0
            dist = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / dist, dx / dist
            if not forward and not reverse and ny < 0 or (not forward and not reverse and ny == 0 and nx < 0):
                nx, ny = -nx, -ny  # lone back edges bend below the ranks, away from self-loops
            cx, cy = mx + nx * offset * 2, my + ny * offset * 2
            a = _clip((x0, y0), su, (cx, cy), u.kind)
            b = _clip((x2, y2), sv, (cx, cy), v.kind)
            d = f"M{a[0]:.1f},{a[1]:.1f} Q{cx:.1f},{cy:.1f} {b[0]:.1f},{b[1]:.1f}"
            lx = 0.25 * a[0] + 0.5 * cx + 0.25 * b[0]
            ly = 0.25 * a[1] + 0.5 * cy + 0.25 * b[1]
            extend(lx, ly, 12)
        title = _xml_escape(f"{u.label} -> {v.label}")
        parts.append(f'<g class="edge"><title>{title}</title><path d="{d}" fill="none" stroke="{color}" '
                     f'stroke-width="{pen}"{dash} marker-end="{marker}"/>')
        lines = (e.labels if graph.kind == "efa" else [e.label]) if e.labels else []
        if lines:
            width = max(_text_width(t, Style.font_size - 1) for t in lines) + 6
            height = 13.0 * len(lines) + 2
            top = ly - height / 2
            parts.append(f'<rect x="{lx - width / 2:.1f}" y="{top:.1f}" width="{width:.1f}" height="{height:.1f}" '
                         f'fill="white" fill-opacity="0.85"/>')
            for k, line in enumerate(lines):
                parts.append(f'<text x="{lx:.1f}" y="{top + 11 + 13 * k:.1f}" text-anchor="middle" '
                             f'fill="{color}" font-size="{Style.font_size - 1}">{_xml_escape(line)}</text>')
            extend(lx - width / 2, top)
            extend(lx + width / 2, top + height)
        parts.append("</g>")
    for n in graph.nodes:
        x, y = pos[n.id]
        rx, ry = node_size(n)
        hl = n.id in highlight
        fill = Style.highlight_fill if hl else Style.node_fill
        stroke = Style.highlight_stroke if hl else Style.node_stroke
        width = 2.0 if hl else 1.0
        body = [f'<g class="node" data-id="{n.id}"><title>{_xml_escape(n.label)}</title>']
        if n.initial:
            body.append(f'<path d="M{x - rx - 30:.1f},{y:.1f} L{x - rx - 1:.1f},{y:.1f}" stroke="{Style.neutral}" '
                        f'marker-end="url(#{uid}-n)"/>')
            extend(x - rx - 32, y)
        if n.kind == "transition":
            body.append(f'<rect x="{x - rx:.1f}" y="{y - ry:.1f}" width="{2 * rx:.1f}" height="{2 * ry:.1f}" '
                        f'fill="#222222"/>')
            body.append(f'<text x="{x:.1f}" y="{y + ry + 13:.1f}" text-anchor="middle">{_xml_escape(n.label)}</text>')
            extend(x, y + ry + 16, _text_width(n.label) / 2)
        elif n.kind == "place":
            body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rx:.1f}" fill="{fill}" stroke="{stroke}" '
                        f'stroke-width="{width}"/>')
            if n.tokens:
                body.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle">{_xml_escape(n.tokens)}</text>')
            body.append(f'<text x="{x:.1f}" y="{y + ry + 13:.1f}" text-anchor="middle">{_xml_escape(n.label)}</text>')
            extend(x, y + ry + 16, max(rx, _text_width(n.label) / 2))
        else:
            body.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" '
                        f'stroke="{stroke}" stroke-width="{width}"/>')
            if n.marked:
                body.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx - 4:.1f}" ry="{ry - 4:.1f}" fill="none" '
                            f'stroke="{stroke}" stroke-width="{width}"/>')
            body.append(f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle">{_xml_escape(n.label)}</text>')
            extend(x, y, max(rx, ry) + 2)
        body.append("</g>")
        parts.append("".join(body))
    for node_id, labels in (stubs or {}).items():
        labels = list(labels)
        if not labels or node_id not in pos:
            continue
        x, y = pos[node_id]
        rx, ry = node_size(nodes[node_id])
        top = y - ry
        if node_id in loop_top:  # self-loops are drawn above the state: start the stub above them
            top = loop_top[node_id]
        length = 26.0
        parts.append(f'<g class="stub" data-id="{node_id}"><title>{_xml_escape(nodes[node_id].label)}: '
                     f'{_xml_escape(", ".join(labels))} not defined</title>'
                     f'<path d="M{x:.1f},{top - 1:.1f} L{x:.1f},{top - length + 1:.1f}" fill="none" '
                     f'stroke="{Style.stub}" stroke-width="1" stroke-dasharray="4,2" marker-end="url(#{uid}-s)"/>')
        text = ", ".join(labels)
        tx = x + 5
        ty = top - length / 2 + 4
        parts.append(f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="start" fill="{Style.stub}" '
                     f'font-size="{Style.font_size - 1}">{_xml_escape(text)}</text>')
        parts.append("</g>")
        extend(x, top - length - 4)
        extend(tx + _text_width(text, Style.font_size - 1) + 2, ty)
    pad = 8
    minx, maxx, miny, maxy = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
    w, h = maxx - minx, maxy - miny
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * 0.75:.0f}pt" height="{h * 0.75:.0f}pt" '
            f'viewBox="{minx:.1f} {miny:.1f} {w:.1f} {h:.1f}" font-family="{Style.font}" '
            f'font-size="{Style.font_size}" class="ultrades-svg"><defs>{defs}</defs>' + "".join(parts) + "</svg>")


def resolve_engine(engine: Optional[str]) -> str:
    """``"graphviz"`` or ``"python"`` for ``engine`` (``None`` or ``"auto"`` picks Graphviz when available).

    The ``ULTRADES_RENDER_ENGINE`` environment variable sets the default.
    """

    engine = (engine or os.environ.get(ENGINE_ENV_VAR) or "auto").lower()
    if engine == "auto":
        return "graphviz" if graphviz_available() else "python"
    if engine not in ("graphviz", "python"):
        raise ValueError("engine must be 'auto', 'graphviz' or 'python'")
    if engine == "graphviz" and not graphviz_available():
        raise RuntimeError("Graphviz 'dot' was not found on PATH; install Graphviz or use engine='python'")
    return engine


_COUNTER = [0]


def render_svg(graph: Graph, engine: Optional[str] = None, highlight: Iterable[str] = (),
               edge_states: Optional[Mapping[EdgeKey, str]] = None,
               stubs: Optional[Mapping[str, Iterable[str]]] = None) -> Tuple[str, str]:
    """Render ``graph``; returns ``(svg, engine_used)``.

    If Graphviz fails on an automatic choice, the Python engine is used instead.
    """

    requested = (engine or os.environ.get(ENGINE_ENV_VAR) or "auto").lower()
    engine = resolve_engine(engine)
    highlight = set(highlight)
    edge_states = dict(edge_states or {})
    if engine == "graphviz":
        try:
            return _render_graphviz(to_dot(graph, highlight, edge_states, stubs=stubs)), "graphviz"
        except Exception:
            if requested == "graphviz":
                raise
    _COUNTER[0] += 1
    uid = f"ud{os.getpid() % 10000}x{_COUNTER[0]}"
    return _render_python(graph, highlight, edge_states, uid, stubs), "python"


def graphviz_positions(graph: Graph, timeout: float = 30.0) -> Optional[Dict[str, Tuple[float, float]]]:
    """Node centers ``{id: (x, y)}`` in pixels from Graphviz ``dot -Tplain``, or ``None``.

    Used by the interactive graph for small models so it starts from the same
    picture as the static diagram.
    """

    if not graphviz_available():
        return None
    try:
        proc = subprocess.run(["dot", "-Tplain"], input=to_dot(graph).encode("utf-8"), capture_output=True,
                              timeout=timeout, check=True)
    except Exception:
        return None
    positions: Dict[str, Tuple[float, float]] = {}
    for line in proc.stdout.decode("utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0] == "node":
            positions[parts[1].strip('"')] = (float(parts[2]) * 72.0, -float(parts[3]) * 72.0)
    return positions
