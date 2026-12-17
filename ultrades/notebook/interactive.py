"""Interactive graph view for large automata, Petri nets and EFAs.

:func:`interactive_graph` produces a self-contained HTML page driven by
Cytoscape.js [FLH+16] (version 3.35.1, MIT license, vendored in
``ultrades/notebook/assets`` so nothing is downloaded at render time). The page
offers pan and zoom (mouse wheel, drag on the background), node dragging, a
search box over state names, and a click on a state highlights its closed
neighborhood (the state, its predecessors and successors) and lists its
outgoing transitions.

Why this design: the page is embedded through an ``<iframe srcdoc=...>``, which
Colab, JupyterLab, classic Notebook and VS Code all display without a widget
extension or a kernel connection, so it also works in a saved notebook (once it
is trusted) and in exported HTML. ipycytoscape needs a front-end extension
(and a custom widget manager in Colab), and pyvis loads vis.js from a CDN by
default. The initial positions come from the same layered layout as the static
diagrams (computed in Python in linear time), so a few thousand states open
instantly; Cytoscape's force-directed and other layouts are one click away.

The cost of embedding the library is about 0.45 MB per output; pass
``cdn=True`` to load it from jsDelivr instead.

References
----------
[FLH+16] M. Franz, C. T. Lopes, G. Huck, Y. Dong, O. Sumer and G. D. Bader,
    "Cytoscape.js: a graph theory library for visualisation and analysis",
    *Bioinformatics* 32(2):309-311, 2016.
"""
from __future__ import annotations

import html as _html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from ultrades.notebook import _graph
import math

from ultrades.notebook._render import Style, graphviz_positions, layers_of

__all__ = ["InteractiveGraph", "interactive_graph", "CYTOSCAPE_VERSION"]

CYTOSCAPE_VERSION = "3.35.1"
_ASSET = Path(__file__).resolve().parent / "assets" / "cytoscape.min.js"
_CDN = f"https://cdn.jsdelivr.net/npm/cytoscape@{CYTOSCAPE_VERSION}/dist/cytoscape.min.js"


def compact_layout(graph: _graph.Graph, dx: float = 110.0, dy: float = 50.0) -> Dict[str, Any]:
    """Layered positions folded into a roughly square block.

    Ranks come from the static layout (:func:`ultrades.notebook._render.layers_of`);
    a rank with more than about ``1.5 sqrt(n)`` nodes is split into several
    adjacent columns so large models do not become one very tall column.
    """

    layers, _ = layers_of(graph, sweeps=2 if len(graph.nodes) > 1500 else 4)
    cap = max(12, int(1.5 * math.sqrt(max(len(graph.nodes), 1))))
    pos: Dict[str, Any] = {}
    column = 0
    for layer in layers:
        chunks = [layer[i:i + cap] for i in range(0, len(layer), cap)] or [[]]
        for chunk in chunks:
            top = (min(cap, max(len(l) for l in layers)) - len(chunk)) * dy / 2
            for i, u in enumerate(chunk):
                pos[u] = (column * dx, top + i * dy)
            column += 1
        column += 0.4
    return pos


def _elements(graph: _graph.Graph) -> List[Dict[str, Any]]:
    pos = None
    if len(graph.nodes) <= 300:
        pos = graphviz_positions(graph)
        if pos is not None and any(n.id not in pos for n in graph.nodes):
            pos = None
    if pos is None:
        pos = compact_layout(graph)
    rank = {}
    for n in graph.nodes:
        rank[n.id] = pos[n.id]
    elements: List[Dict[str, Any]] = []
    for n in graph.nodes:
        x, y = pos.get(n.id, (0.0, 0.0))
        data = {"id": n.id, "label": n.label, "kind": n.kind, "marked": n.marked, "initial": n.initial,
                "w": max(30, int(len(n.label) * 6.5 + 16))}
        if n.tokens:
            data["tokens"] = n.tokens
        elements.append({"group": "nodes", "data": data, "position": {"x": round(x, 1), "y": round(y, 1)}})
        if n.initial:
            elements.append({"group": "nodes", "data": {"id": "__init_" + n.id, "label": "", "kind": "init"},
                             "position": {"x": round(x - 70, 1), "y": round(y, 1)}})
            elements.append({"group": "edges", "data": {"id": "__ie_" + n.id, "source": "__init_" + n.id,
                                                        "target": n.id, "label": "", "ctrl": "n"}})
    for i, e in enumerate(graph.edges):
        ctrl = "n" if e.controllable is None else ("c" if e.controllable else "u")
        label = "\n".join(e.labels) if graph.kind == "efa" else e.label
        data = {"id": f"e{i}", "source": e.source, "target": e.target, "label": label, "ctrl": ctrl}
        if e.source != e.target:
            (x0, y0), (x1, y1) = rank[e.source], rank[e.target]
            backward = x1 < x0 - 1
            skipping = abs(y1 - y0) < 1 and abs(x1 - x0) > 160
            if backward or skipping:
                # Bend edges that go back or jump over nodes of the same row (unbundled Bezier).
                data["cpd"] = round(30 + 0.12 * abs(x1 - x0), 1)
        elements.append({"group": "edges", "data": data})
    return elements


_STYLE = [
    {"selector": "node", "style": {"label": "data(label)", "text-valign": "center", "text-halign": "center",
                                   "font-size": 11, "background-color": "#ffffff", "border-width": 1.5,
                                   "border-color": "#333", "width": "data(w)", "height": 30,
                                   "shape": "ellipse", "min-zoomed-font-size": 6}},
    {"selector": "node[?marked]", "style": {"border-style": "double", "border-width": 5}},
    {"selector": "node[kind = 'place']", "style": {"width": 30, "height": 30, "label": "data(label)",
                                                   "text-valign": "bottom", "text-margin-y": 4}},
    {"selector": "node[kind = 'transition']", "style": {"shape": "rectangle", "width": 8, "height": 32,
                                                        "background-color": "#222", "text-valign": "bottom",
                                                        "text-margin-y": 4}},
    {"selector": "node[kind = 'init']", "style": {"width": 1, "height": 1, "opacity": 0, "events": "no"}},
    {"selector": "edge", "style": {"curve-style": "bezier", "target-arrow-shape": "triangle", "width": 1.3,
                                   "arrow-scale": 0.9, "label": "data(label)", "font-size": 10,
                                   "text-wrap": "wrap", "text-background-color": "#fff",
                                   "text-background-opacity": 0.85, "text-background-padding": 1,
                                   "min-zoomed-font-size": 7, "loop-direction": "-45deg", "loop-sweep": "-40deg"}},
    {"selector": "edge[cpd]", "style": {"curve-style": "unbundled-bezier", "control-point-distances": "data(cpd)",
                                        "control-point-weights": 0.5}},
    {"selector": "edge[ctrl = 'c']", "style": {"line-color": Style.controllable,
                                              "target-arrow-color": Style.controllable, "color": Style.controllable}},
    {"selector": "edge[ctrl = 'u']", "style": {"line-color": Style.uncontrollable, "line-style": "dashed",
                                              "target-arrow-color": Style.uncontrollable,
                                              "color": Style.uncontrollable}},
    {"selector": "edge[ctrl = 'n']", "style": {"line-color": "#333", "target-arrow-color": "#333", "color": "#333"}},
    {"selector": ".match", "style": {"background-color": Style.highlight_fill, "border-color": Style.highlight_stroke,
                                     "border-width": 3}},
    {"selector": ".focus", "style": {"background-color": Style.highlight_fill, "border-color": Style.highlight_stroke,
                                     "border-width": 3}},
    {"selector": ".faded", "style": {"opacity": 0.12}},
    {"selector": "edge.near", "style": {"width": 2.6}},
]

_SCRIPT = r"""
var D = JSON.parse(document.getElementById('ud-data').textContent);
var big = D.elements.length > 4000;
var cy = cytoscape({container: document.getElementById('cy'), elements: D.elements, style: D.style,
  layout: {name: 'preset', fit: true, padding: 20}, minZoom: 0.005, maxZoom: 6,
  textureOnViewport: big, hideEdgesOnViewport: big, pixelRatio: big ? 1 : 'auto'});
var info = document.getElementById('info');
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function clearMarks(){cy.elements().removeClass('faded focus match near');}
function describe(n){
  var out = n.outgoers('edge').filter(function(e){return e.target().data('kind')!=='init';});
  var inc = n.incomers('edge').filter(function(e){return e.source().data('kind')!=='init';});
  var rows = out.map(function(e){return '<li>'+esc(e.data('label')||'')+' &rarr; '+esc(e.target().data('label'))+'</li>';}).slice(0,40).join('');
  return '<b>'+esc(n.data('label'))+'</b>'+(n.data('marked')?' (marked)':'')+(n.data('initial')?' (initial)':'')+
    (n.data('tokens')?' tokens: '+esc(n.data('tokens')):'')+'<br>'+out.length+' outgoing, '+inc.length+' incoming'+
    (rows?'<ul style="margin:2px 0 0 16px;padding:0">'+rows+(out.length>40?'<li>...</li>':'')+'</ul>':'');
}
cy.on('tap','node',function(evt){var n=evt.target; if(n.data('kind')==='init')return; clearMarks();
  var hood=n.closedNeighborhood(); cy.elements().not(hood).addClass('faded'); n.addClass('focus');
  hood.edges().addClass('near'); info.innerHTML=describe(n);});
cy.on('tap',function(evt){if(evt.target===cy){clearMarks(); info.innerHTML=D.summary;}});
var search=document.getElementById('search');
search.addEventListener('input',function(){clearMarks(); var q=search.value.trim().toLowerCase();
  if(!q){info.innerHTML=D.summary;return;}
  var hits=cy.nodes().filter(function(n){return n.data('kind')!=='init' && String(n.data('label')).toLowerCase().indexOf(q)>=0;});
  hits.addClass('match'); info.innerHTML=hits.length+' match'+(hits.length===1?'':'es')+' for "'+esc(q)+'"';
  if(hits.length===1){info.innerHTML+=': '+describe(hits[0]);}
  if(hits.length>0&&hits.length<=200){cy.animate({fit:{eles:hits,padding:60}},{duration:250});}});
document.getElementById('fit').onclick=function(){cy.fit(undefined,20);};
document.getElementById('labels').onchange=function(){cy.style().selector('edge').style('label',this.checked?'data(label)':'').update();};
document.getElementById('layout').onchange=function(){var name=this.value;
  var opts={name:name,animate:false,fit:true,padding:20};
  if(name==='breadthfirst'){opts.directed=true;opts.roots=cy.nodes('[?initial]');}
  if(name==='cose'){opts.numIter=cy.nodes().length>500?250:1000;opts.nodeRepulsion=8000;}
  if(name==='preset'){cy.nodes().forEach(function(n){n.position(D.positions[n.id()]);});cy.fit(undefined,20);return;}
  cy.layout(opts).run();};
info.innerHTML=D.summary;
"""


class InteractiveGraph:
    """A pan/zoom/search view of a graph (see :func:`interactive_graph`).

    ``elements`` is the Cytoscape.js element list (nodes with their layered
    positions, then edges); :meth:`to_json` serializes it; ``html`` is the
    standalone document and :meth:`save` writes it to a file.
    """

    def __init__(self, graph: _graph.Graph, height: int = 600, cdn: bool = False) -> None:
        self.graph = graph
        self.height = int(height)
        self.cdn = bool(cdn)
        self.elements = _elements(graph)
        self.html = self._document()

    def to_json(self) -> str:
        """The Cytoscape.js elements as JSON."""

        return json.dumps(self.elements)

    def _summary(self) -> str:
        s = self.graph.stats
        if self.graph.kind == "petri":
            text = f"{s['places']} places, {s['transitions']} transitions"
        elif self.graph.kind == "efa":
            text = f"{s['locations']} locations, {s['transitions']} transitions"
        else:
            text = f"{s['states']} states, {s['transitions']} transitions, {s['marked']} marked"
        name = _html.escape(self.graph.name)
        return (f"<b>{name}</b> {text}. Click a state to highlight its neighborhood; scroll to zoom; drag to pan."
                if name else text)

    def _document(self) -> str:
        positions = {e["data"]["id"]: e["position"] for e in self.elements if e["group"] == "nodes"}
        payload = json.dumps({"elements": self.elements, "style": _STYLE, "positions": positions,
                              "summary": self._summary()}).replace("</", "<\\/")
        if self.cdn:
            lib = f'<script src="{_CDN}"></script>'
        else:
            lib = "<script>" + _ASSET.read_text(encoding="utf-8") + "</script>"
        legend = ("" if self.graph.kind == "petri" else
                  f"<span style='color:{Style.controllable}'>&#8212; controllable</span> "
                  f"<span style='color:{Style.uncontrollable}'>- - uncontrollable</span>")
        return ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
                "html,body{margin:0;height:100%;font:12px Helvetica,Arial,sans-serif}"
                "#bar{padding:4px;border-bottom:1px solid #ddd;display:flex;gap:6px;align-items:center;flex-wrap:wrap}"
                "#wrap{display:flex;height:calc(100% - 34px)}#cy{flex:1;min-width:0}"
                "#info{width:240px;padding:6px;border-left:1px solid #ddd;overflow:auto}</style>"
                f"{lib}</head><body><div id='bar'><input id='search' placeholder='Search states...' "
                "style='width:160px'><button id='fit'>Fit</button><label>Layout <select id='layout'>"
                "<option value='preset'>layered</option><option value='breadthfirst'>breadth-first</option>"
                "<option value='cose'>force-directed (slow when large)</option><option value='concentric'>concentric</option>"
                "<option value='circle'>circle</option><option value='grid'>grid</option></select></label>"
                "<label><input type='checkbox' id='labels' checked> edge labels</label>"
                f"<span>{legend}</span></div><div id='wrap'><div id='cy'></div><div id='info'></div></div>"
                f"<script type='application/json' id='ud-data'>{payload}</script>"
                f"<script>{_SCRIPT}</script></body></html>")

    def _repr_html_(self) -> str:
        return (f'<iframe srcdoc="{_html.escape(self.html, quote=True)}" style="width:100%;height:{self.height}px;'
                f'border:1px solid #ddd" sandbox="allow-scripts"></iframe>')

    def save(self, path: str) -> None:
        """Write the standalone HTML page to ``path``."""

        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.html)

    def __repr__(self) -> str:
        nodes = sum(1 for e in self.elements if e["group"] == "nodes" and e["data"].get("kind") != "init")
        return f"<InteractiveGraph {self.graph.name!r}: {nodes} nodes>"


def interactive_graph(obj: Any, height: int = 600, max_nodes: Optional[int] = 5000, cdn: bool = False,
                      marking: Any = None) -> InteractiveGraph:
    """Interactive, searchable view of an automaton, Petri net or EFA.

    Parameters
    ----------
    obj:
        ``DeterministicFiniteAutomaton``, ``NondeterministicFiniteAutomaton``,
        ``PetriNet`` or ``ExtendedFiniteAutomaton``.
    height:
        Height of the view in pixels.
    max_nodes:
        Refuse (with ``ValueError``) to build views larger than this; browsers
        stay responsive up to a few thousand states. ``None`` removes the limit.
    cdn:
        Load Cytoscape.js from jsDelivr instead of embedding it (smaller
        notebooks, but needs network access when the output is shown).
    marking:
        Petri nets only: token counts to show.
    """

    size = _graph.size_of(obj)
    if max_nodes is not None and size > max_nodes:
        raise ValueError(f"{size} nodes is above max_nodes={max_nodes}; pass max_nodes=None to draw it anyway")
    return InteractiveGraph(_graph.graph_of(obj, marking=marking), height=height, cdn=cdn)
