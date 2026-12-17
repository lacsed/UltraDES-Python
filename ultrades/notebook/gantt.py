"""Gantt charts and makespan curves for UltraDES.MaxPlus models (matplotlib).

What the library computes
-------------------------
UltraDES.MaxPlus models *heaps of pieces* [GM99], [Gau95]: a ``HeapModel``
has a set of *slots* (resources) and one *piece* per event; a piece occupies
some slots and has a lower contour ``l(a)`` and an upper contour ``u(a)`` on
them (``HeapPiece.Task(d, slots)`` is the rectangle with ``l = 0`` and ``u = d``).
Piling the pieces of a word ``w = a1 ... an`` updates the *upper contour*
``x(w)`` (one time per slot) through the max-plus matrices
``M(a)[r, s] = u(a)_r - l(a)_s`` for ``r, s`` in the slots of ``a``:
``x(wa) = M(a) ⊗ x(w)`` [GM99, Section II]. The *height* ``max_s x(w)_s`` is
the makespan of the schedule in which every task starts as soon as all its
resources are free, in the order given by the word.

This module only reads what the library computes (``UpperContour`` through
:func:`ultrades.maxplus.upper_contour`, ``Height``, ``WorstCaseHeights``,
``BestCaseHeight``, ``WorstCaseGrowthRate`` and ``MaxPlusLinearSystem.Simulate``)
and the pieces' own contours (``HeapModel.Pieces``):

* :func:`heap_schedule` reconstructs when each piece sits on each slot: after
  piece ``a`` is added the contour of an occupied slot ``r`` is
  ``x'_r = t + u(a)_r``, where ``t = max_s (x_s - l(a)_s)`` is how far the piece
  fell [GM99, eq. (2)]; so slot ``r`` is busy over
  ``[t + l(a)_r, t + u(a)_r]``. The value ``t`` is read back from the
  library's contour, not recomputed.
* :func:`plot_gantt` draws those intervals, one row per slot.
* :func:`makespan_curve` / :func:`plot_makespan` give the height after each
  prefix of one or more words.
* :func:`plot_worst_case_heights` draws the largest (and optionally the
  smallest) heap height over all words of length ``n`` of a DFA, with the
  asymptotic growth rate (the max-plus spectral radius) [Gau95, Sections III-V].
* :func:`plot_daters` draws the daters ``x_i(k)`` (date of the ``k``-th firing of
  transition ``i``) of a max-plus linear system [BCOQ92, Section 2.5, 5.2].

The library does not return the words that attain the worst or best case, so
the worst-case curve has no matching Gantt chart.

References
----------
[BCOQ92] F. Baccelli, G. Cohen, G. J. Olsder and J.-P. Quadrat, *Synchronization
    and Linearity*. Wiley, 1992.
[Gau95] S. Gaubert, "Performance evaluation of (max,+) automata", *IEEE Trans.
    Autom. Control* 40(12):2014-2025, 1995. doi:10.1109/9.478227
[GM99] S. Gaubert and J. Mairesse, "Modeling and analysis of timed Petri nets
    using heaps of pieces", *IEEE Trans. Autom. Control* 44(4):683-697, 1999.
    doi:10.1109/9.754807
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union

from ultrades.notebook._requirements import require

__all__ = ["Bar", "HeapSchedule", "heap_schedule", "plot_gantt", "makespan_curve", "plot_makespan",
           "plot_worst_case_heights", "plot_daters"]


def _mp():
    import ultrades.maxplus as mp

    return mp


@dataclass
class Bar:
    """Slot ``slot`` is occupied by the ``index``-th piece (event ``event``) over ``[start, end]``."""

    index: int
    event: str
    slot: str
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass
class HeapSchedule:
    """Result of :func:`heap_schedule`.

    ``contours[k]`` is the upper contour after the first ``k`` pieces (as returned
    by the library, ``contours[0]`` is the initial contour), ``heights[k]`` its
    maximum, and ``offsets[k-1]`` how far the ``k``-th piece fell.
    """

    slots: List[str]
    word: List[str]
    bars: List[Bar] = field(default_factory=list)
    contours: List[List[float]] = field(default_factory=list)
    heights: List[float] = field(default_factory=list)
    offsets: List[float] = field(default_factory=list)

    @property
    def makespan(self) -> float:
        """Height of the whole heap (the library's ``Height`` of the word)."""

        return self.heights[-1]

    def to_records(self) -> List[Dict[str, Any]]:
        """Bars as dictionaries (handy for ``pandas.DataFrame``)."""

        return [{"index": b.index, "event": b.event, "slot": b.slot, "start": b.start, "end": b.end,
                 "duration": b.duration} for b in self.bars]


def _piece_table(model: Any) -> Dict[str, Any]:
    from ultrades._interop import unwrap

    return {str(kv.Key): kv.Value for kv in unwrap(model).Pieces}


def heap_schedule(model: Any, word: Iterable[Any], initial_contour: Optional[Sequence[float]] = None) -> HeapSchedule:
    """Occupation intervals of each slot when the pieces of ``word`` are piled up.

    Parameters
    ----------
    model:
        A ``HeapModel`` (:func:`ultrades.maxplus.heap_model`).
    word:
        Events (objects or wrappers) in piling order.
    initial_contour:
        Initial upper contour, one value per slot (default: all zeros, the
        library's default unit vector).

    The contour after every prefix comes from :func:`ultrades.maxplus.upper_contour`;
    see the module documentation for how intervals follow from it [GM99].
    """

    mp = _mp()
    from ultrades._interop import unwrap

    slots = [str(s) for s in unwrap(model).Slots]
    pieces = _piece_table(model)
    contour = [0.0] * len(slots) if initial_contour is None else [float(v) for v in initial_contour]
    if len(contour) != len(slots):
        raise ValueError(f"initial_contour must have {len(slots)} values (one per slot)")
    word = list(word)
    names = [str(unwrap(a)) for a in word]
    result = HeapSchedule(slots, names, contours=[list(contour)], heights=[max(contour) if contour else 0.0])
    index = {s: i for i, s in enumerate(slots)}
    for k, (event, name) in enumerate(zip(word, names)):
        if name not in pieces:
            raise ValueError(f"Event '{name}' has no piece in this heap model")
        piece = pieces[name]
        lower = {str(kv.Key): float(kv.Value) for kv in piece.Lower}
        upper = {str(kv.Key): float(kv.Value) for kv in piece.Upper}
        new = mp.upper_contour(model, [event], contour)
        if lower:
            # t = x'_r - u_r for any occupied slot r (all equal by construction).
            offsets = [new[index[r]] - upper[r] for r in lower]
            t = max(offsets)
            for r in sorted(lower, key=index.__getitem__):
                result.bars.append(Bar(k, name, r, t + lower[r], t + upper[r]))
        else:
            t = float("nan")
        result.offsets.append(t)
        contour = list(new)
        result.contours.append(contour)
        result.heights.append(max(contour) if contour else 0.0)
    return result


def _axes(ax: Any, figsize):
    plt = require("matplotlib.pyplot", "plotting")
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize)
    return ax


def _colors(n: int):
    plt = require("matplotlib.pyplot", "plotting")
    cmap = plt.get_cmap("tab20" if n > 10 else "tab10")
    return [cmap(i % cmap.N) for i in range(max(n, 1))]


def plot_gantt(model: Any, word: Iterable[Any], initial_contour: Optional[Sequence[float]] = None, ax: Any = None,
               title: Optional[str] = None, annotate: bool = True, figsize=(9, None)) -> Any:
    """Gantt chart of the heap of ``word``: one row per slot, one bar per occupation.

    Bars of the same event share a color and are labelled with the event name
    and its position in the word. The dashed line marks the makespan (the heap
    height). Returns the matplotlib ``Axes``; the data is in
    :func:`heap_schedule`.
    """

    require("matplotlib.pyplot", "plot_gantt")
    schedule = heap_schedule(model, word, initial_contour)
    rows = len(schedule.slots)
    if figsize[1] is None:
        figsize = (figsize[0], 1.0 + 0.55 * max(rows, 1))
    ax = _axes(ax, figsize)
    events = sorted(set(schedule.word), key=schedule.word.index)
    palette = dict(zip(events, _colors(len(events))))
    ypos = {s: rows - 1 - i for i, s in enumerate(schedule.slots)}
    for b in schedule.bars:
        ax.barh(ypos[b.slot], b.duration, left=b.start, height=0.6, color=palette[b.event], edgecolor="black",
                linewidth=0.6)
        if annotate and b.duration > 0:
            ax.text(b.start + b.duration / 2, ypos[b.slot], f"{b.event}#{b.index + 1}", ha="center", va="center",
                    fontsize=8, clip_on=True)
    ax.axvline(schedule.makespan, color="black", linestyle="--", linewidth=1)
    ax.text(schedule.makespan, rows - 0.45, f" makespan {schedule.makespan:g}", va="bottom", fontsize=8)
    ax.set_yticks([ypos[s] for s in schedule.slots])
    ax.set_yticklabels(schedule.slots)
    ax.set_ylim(-0.6, rows - 0.1 + 0.4)
    ax.set_xlabel("time")
    ax.set_ylabel("slot (resource)")
    ax.set_xlim(left=min([0.0] + [b.start for b in schedule.bars]))
    ax.set_title(title or "Heap of pieces: " + " ".join(schedule.word))
    ax.grid(axis="x", alpha=0.3)
    ax.schedule = schedule
    return ax


def makespan_curve(model: Any, word: Iterable[Any], initial_contour: Optional[Sequence[float]] = None) -> List[float]:
    """Heap height after each prefix of ``word`` (index 0 is the empty word) [GM99]."""

    return heap_schedule(model, word, initial_contour).heights


def plot_makespan(model: Any, words: Union[Iterable[Any], Mapping[str, Iterable[Any]]],
                  initial_contour: Optional[Sequence[float]] = None, ax: Any = None, title: Optional[str] = None,
                  figsize=(7, 3.5)) -> Any:
    """Makespan (heap height) against the number of pieces, for one or more words.

    ``words`` is one word or a mapping ``{label: word}`` to compare sequences.
    """

    require("matplotlib.pyplot", "plot_makespan")
    if isinstance(words, Mapping):
        series = {str(k): list(v) for k, v in words.items()}
    else:
        w = list(words)
        series = {" ".join(str(getattr(a, "_to_csharp", lambda a=a: a)()) for a in w) or "empty": w}
    ax = _axes(ax, figsize)
    for (label, w), color in zip(series.items(), _colors(len(series))):
        heights = makespan_curve(model, w, initial_contour)
        ax.plot(range(len(heights)), heights, marker="o", markersize=3, color=color, label=label)
    ax.set_xlabel("pieces piled (prefix length)")
    ax.set_ylabel("makespan (heap height)")
    ax.set_title(title or "Makespan along the sequence")
    ax.grid(alpha=0.3)
    if len(series) > 1 or len(next(iter(series))) < 40:
        ax.legend(fontsize=8)
    return ax


def plot_worst_case_heights(automaton: Any, dfa: Any, max_length: int, initial_contour: Any = None,
                            best_case: bool = False, growth_rate: bool = True, ax: Any = None,
                            title: Optional[str] = None, max_words: int = 1_000_000, figsize=(7, 3.5)) -> Any:
    """Largest heap height over the words of length ``n`` of ``dfa``, for ``n = 0..max_length``.

    Uses :func:`ultrades.maxplus.worst_case_heights` [Gau95, Section III]. With
    ``growth_rate=True`` the line ``ρ n`` with ``ρ`` =
    :func:`ultrades.maxplus.worst_case_growth_rate` (the asymptotic height per
    piece, Section IV) is drawn for reference; ``best_case=True`` adds
    :func:`ultrades.maxplus.best_case_height` for each length (Section V; an
    exhaustive search limited by ``max_words``).
    """

    require("matplotlib.pyplot", "plot_worst_case_heights")
    mp = _mp()
    ax = _axes(ax, figsize)
    worst = mp.worst_case_heights(automaton, dfa, max_length, initial_contour)
    n = list(range(len(worst)))
    ax.plot(n, worst, marker="o", markersize=3, label="worst case")
    if best_case:
        best = [mp.best_case_height(automaton, dfa, k, max_words) for k in n]
        ax.plot(n, best, marker="s", markersize=3, label="best case")
    if growth_rate:
        rho = mp.worst_case_growth_rate(automaton, dfa)
        if math.isfinite(rho):
            ax.plot(n, [rho * k for k in n], linestyle="--", color="grey", label=f"growth rate \u03c1 = {rho:g}")
    ax.set_xlabel("word length n")
    ax.set_ylabel("heap height")
    ax.set_title(title or "Heap height over the words of the automaton")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return ax


def plot_daters(system: Any, x0: Sequence[Any], inputs: Iterable[Sequence[Any]], which: str = "x",
                labels: Optional[Sequence[str]] = None, ax: Any = None, title: Optional[str] = None,
                figsize=(7, 3.5)) -> Any:
    """Daters of a max-plus linear system, simulated by :func:`ultrades.maxplus.simulate`.

    ``x_i(k)`` is the date of the ``k``-th occurrence of event ``i`` in
    ``x(k) = A ⊗ x(k-1) ⊕ B ⊗ u(k)``, ``y(k) = C ⊗ x(k)`` [BCOQ92, Sections 2.5 and
    5.2]; ``which`` selects ``"x"`` (states) or ``"y"`` (outputs). Entries equal to
    ε (-inf) are not drawn.
    """

    require("matplotlib.pyplot", "plot_daters")
    mp = _mp()
    trajectory = mp.simulate(system, x0, list(inputs))
    values = [x if which == "x" else y for x, y in trajectory]
    ax = _axes(ax, figsize)
    width = len(values[0]) if values else 0
    names = list(labels) if labels else [f"{which}{i + 1}" for i in range(width)]
    for i in range(width):
        ks = [k for k, v in enumerate(values) if math.isfinite(v[i])]
        ax.step(ks, [values[k][i] for k in ks], where="post", marker="o", markersize=3, label=names[i])
    ax.set_xlabel("event counter k")
    ax.set_ylabel("date")
    ax.set_title(title or "Daters of the max-plus linear system")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return ax
