"""Notebook tools for UltraDES-Python: diagrams, simulator, MaxPlus charts, interactive graphs.

Importing :mod:`ultrades.automata`, :mod:`ultrades.petrinets` or
:mod:`ultrades.efa` inside IPython/Jupyter turns on the rich display, so an
automaton written as the last expression of a cell is drawn as an SVG diagram.

==========================================  ===========================================  ======================
Function                                    What it does                                 Needs
==========================================  ===========================================  ======================
:func:`render`, :func:`to_svg`, :func:`to_dot` static diagram of a DFA, NFA, Petri net, EFA  core (Graphviz optional)
:func:`interactive_graph`                   pan/zoom/search view for large models        core
:class:`Simulator`, :func:`trajectory`      programmatic step-by-step execution          core
:func:`play`                                animation of a given word                    core
:func:`simulate`                            clickable simulator widget                   ``ipywidgets``
:func:`plot_gantt`, :func:`plot_makespan`,  heaps-of-pieces Gantt chart and makespan,    ``matplotlib``
:func:`plot_worst_case_heights`,            worst/best case, daters (UltraDES.MaxPlus)
:func:`plot_daters`
==========================================  ===========================================  ======================

Install everything with ``pip install "ultrades-python[notebook]"`` (adds
ipywidgets, matplotlib and the ``graphviz`` Python package; the Graphviz ``dot``
program itself comes from your system package manager and is optional).
"""
from __future__ import annotations

from ultrades.notebook._render import Style, graphviz_available
from ultrades.notebook._requirements import MissingDependencyError
from ultrades.notebook.display import (
    Diagram,
    DisplayOptions,
    disable_rich_display,
    enable_rich_display,
    options,
    render,
    summary,
    to_dot,
    to_svg,
)
from ultrades.notebook.gantt import (
    Bar,
    HeapSchedule,
    heap_schedule,
    makespan_curve,
    plot_daters,
    plot_gantt,
    plot_makespan,
    plot_worst_case_heights,
)
from ultrades.notebook.interactive import InteractiveGraph, interactive_graph
from ultrades.notebook.simulator import Animation, Simulator, play, simulate, trajectory

__all__ = [
    "Animation",
    "Bar",
    "Diagram",
    "DisplayOptions",
    "HeapSchedule",
    "InteractiveGraph",
    "MissingDependencyError",
    "Simulator",
    "Style",
    "disable_rich_display",
    "enable_rich_display",
    "graphviz_available",
    "heap_schedule",
    "interactive_graph",
    "makespan_curve",
    "options",
    "play",
    "plot_daters",
    "plot_gantt",
    "plot_makespan",
    "plot_worst_case_heights",
    "render",
    "simulate",
    "summary",
    "to_dot",
    "to_svg",
    "trajectory",
]
