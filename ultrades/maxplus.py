"""Max-plus algebra, timed event graphs and heaps of pieces (UltraDES.MaxPlus 3.1.0).

Importing this module downloads and loads the companion NuGet package
``UltraDES.MaxPlus`` (see :func:`ultrades.add_maxplus_reference`).

The max-plus semiring is ``(R ∪ {-∞}, ⊕ = max, ⊗ = +)`` with zero
``ε = -∞`` and unit ``e = 0`` [BCOQ92, Chapter 3], [HOW06, Chapter 1]. The C#
types ``MaxPlus`` and ``MinPlus`` overload ``+`` as ⊕ and ``*`` as ⊗, and
pythonnet exposes these operators directly, so ``maxplus(3) + maxplus(5)`` is
``5`` and ``maxplus(3) * maxplus(5)`` is ``8``. Matrices follow the convention of
Baccelli et al.: ``A[i, j]`` is the weight of the arc ``j -> i`` of the
precedence graph.

Contents:

* scalars, vectors and matrices (:func:`maxplus`, :func:`vector`, :func:`matrix`,
  :func:`parse_matrix`, ...), conversion back to Python numbers
  (:func:`to_float`, :func:`to_list`, :func:`to_lists`);
* Kleene star and plus, residuation and linear equations [BCOQ92, 3.2, 4.4];
* spectral theory: eigenvalue by Karp's algorithm [Kar78], Howard policy
  iteration [CCGMQ98], eigenvectors, critical graph, cyclicity and transient
  [BCOQ92, 3.7], [HOW06, Chapters 2-4];
* max-plus linear systems ``x(k) = A x(k-1) ⊕ B u(k)``, ``y(k) = C x(k)``
  [BCOQ92, 5.2, 5.6];
* timed event graphs [BCOQ92, 2.5] and heaps of pieces / (max,+) automata
  [Gau95], [GM99];
* min-plus algebra and, on .NET 8+, the generic ``SemiringMatrix<T>``.

References:
    [BCOQ92] F. Baccelli, G. Cohen, G. J. Olsder and J.-P. Quadrat,
    "Synchronization and Linearity", Wiley, 1992.
    [HOW06] B. Heidergott, G. J. Olsder and J. van der Woude, "Max Plus at
    Work", Princeton University Press, 2006.
    [But10] P. Butkovic, "Max-linear Systems: Theory and Algorithms",
    Springer, 2010. doi:10.1007/978-1-84996-299-5
    [CG79] R. A. Cuninghame-Green, "Minimax Algebra", LNEMS 166, Springer, 1979.
    [Kar78] R. M. Karp, "A characterization of the minimum cycle mean in a
    digraph", Discrete Math. 23(3), 309-311, 1978.
    doi:10.1016/0012-365X(78)90011-0
    [CCGMQ98] J. Cochet-Terrasson, G. Cohen, S. Gaubert, M. McGettrick and
    J.-P. Quadrat, "Numerical computation of spectral elements in max-plus
    algebra", IFAC SSC 1998. doi:10.1016/S1474-6670(17)42067-2
    [Gau95] S. Gaubert, "Performance evaluation of (max,+) automata", IEEE
    TAC 40(12), 2014-2025, 1995. doi:10.1109/9.478227
    [GM99] S. Gaubert and J. Mairesse, "Modeling and analysis of timed Petri
    nets using heaps of pieces", IEEE TAC 44(4), 683-697, 1999.
    doi:10.1109/9.754807
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from ultrades import add_maxplus_reference

add_maxplus_reference()

from ultrades._interop import Int32, double_matrix, net_array, net_dict, net_list, unwrap  # noqa: E402

from System import Array, Double, Int64, Object, String  # noqa: E402
from UltraDES import AbstractEvent  # noqa: E402
from UltraDES.MaxPlus import (  # noqa: E402
    CriticalGraph,
    HeapAutomaton,
    HeapModel,
    HeapPiece,
    HowardOptions,
    HowardResult,
    MaxPlus,
    MaxPlusFormat,
    MaxPlusLinearSystem,
    MaxPlusMatrix,
    MaxPlusTolerance,
    MaxPlusVector,
    MinPlus,
    MinPlusMatrix,
    PrecedenceGraph,
    Spectral,
    TegPlace,
    TimedEventGraph,
    TransientResult,
)

try:  # SemiringMatrix<T> and ISemiring<T> only exist in the net8.0 build
    from UltraDES.MaxPlus import ISemiring, SemiringMatrix  # noqa: E402
except ImportError:  # pragma: no cover - netstandard2.1 build
    ISemiring = None
    SemiringMatrix = None

#: Zero element ε = -∞ (neutral for ⊕ = max, absorbing for ⊗ = +).
EPSILON = MaxPlus.Epsilon
#: Unit element e = 0 (neutral for ⊗).
E = MaxPlus.E
#: Top element +∞.
TOP = MaxPlus.Top
#: Min-plus zero element ε = +∞ (neutral for ⊕ = min, absorbing for ⊗ = +).
MINPLUS_EPSILON = MinPlus.Epsilon
#: Min-plus unit element e = 0 (neutral for ⊗).
MINPLUS_E = MinPlus.E
#: Min-plus top element -∞.
MINPLUS_TOP = MinPlus.Top
#: Default numerical tolerance of the C# algorithms.
TOLERANCE = float(MaxPlusTolerance.Default)

Number = Union[int, float, Any]

_MINPLUS_TO_MAXPLUS_OP = None

__all__ = [
    "CriticalGraph", "E", "EPSILON", "HeapAutomaton", "HeapModel", "HeapPiece", "HowardOptions", "HowardResult",
    "ISemiring", "MINPLUS_E", "MINPLUS_EPSILON", "MINPLUS_TOP", "MaxPlus", "MaxPlusFormat", "MaxPlusLinearSystem",
    "MaxPlusMatrix", "MaxPlusTolerance", "MaxPlusVector", "MinPlus", "MinPlusMatrix", "PrecedenceGraph",
    "SemiringMatrix", "Spectral", "TOP", "TegPlace", "TimedEventGraph", "TOLERANCE", "TransientResult",
    "approximately_equals", "automaton_matrix", "basis_vector", "best_case_height", "column", "critical_graph",
    "cycle_time", "cycle_time_vector", "cyclicity", "dot", "eigenvalue", "eigenvectors", "epsilon_vector",
    "feedback", "from_semiring_matrix", "greatest_subsolution", "has_semiring_matrix", "heap_automaton",
    "heap_model", "heap_piece", "height", "howard", "identity", "implicit_matrices", "impulse_response",
    "input_matrices", "is_e", "is_epsilon", "is_finite", "is_irreducible", "is_live", "is_square", "is_top",
    "just_in_time_input", "left_divide", "less_than_or_equal", "linear_system", "matrix", "max_initial_tokens",
    "maxplus", "minplus", "minplus_identity", "minplus_matrix", "minplus_zero", "morphism", "output_matrix",
    "parallel", "parse_matrix", "parse_scalar", "parse_vector", "plus", "power", "precedence_graph",
    "right_divide", "row", "scalar_power", "scale", "semiring_identity", "semiring_matrix",
    "semiring_multiply_vector", "semiring_zero", "series", "shape", "simulate", "solve_exactly",
    "solve_fixed_point", "star", "strongly_connected_components", "task", "teg_place", "timed_event_graph",
    "to_first_order_system", "to_float", "to_list", "to_lists", "to_maxplus", "to_maxplus_matrix", "to_minplus",
    "to_minplus_matrix", "top_vector", "transient", "transpose", "try_parse_matrix", "try_parse_scalar",
    "try_parse_vector", "unit_vector", "upper_contour", "vector", "vector_max", "vector_min", "with_element",
    "with_entry", "word_morphism", "worst_case_growth_rate", "worst_case_heights", "zero",
]


# --- scalars -------------------------------------------------------------------------------
def _scalar(value: Number):
    value = unwrap(value)
    if isinstance(value, (MaxPlus,)):
        return value
    if isinstance(value, str):
        return MaxPlus.Parse(value, None)
    if value is None:
        return MaxPlus.Epsilon
    return MaxPlus(float(value))


def maxplus(value: Number) -> Any:
    """A max-plus scalar; ``None``, ``float('-inf')`` or ``"ε"`` give ε, ``"e"`` gives 0."""

    return _scalar(value)


def minplus(value: Number) -> Any:
    """A min-plus scalar (ε = +∞, ⊕ = min, ⊗ = +) [BCOQ92, 3.2]."""

    value = unwrap(value)
    if isinstance(value, MinPlus):
        return value
    if isinstance(value, str):
        return MinPlus.Parse(value, None)
    if value is None:
        return MinPlus.Epsilon
    return MinPlus(float(value))


def to_float(value: Any) -> float:
    """Python float of a scalar (ε of max-plus is ``-inf``, of min-plus ``+inf``)."""

    value = unwrap(value)
    if isinstance(value, (int, float)):
        return float(value)
    return float(value.Value)


def parse_scalar(text: str, minplus_algebra: bool = False) -> Any:
    """Parse a max-plus or min-plus scalar such as ``"ε"``, ``"eps"``, ``"-inf"``, ``"e"``, ``"top"`` or a number."""

    cls = MinPlus if minplus_algebra else MaxPlus
    return cls.Parse(str(text), None)


def try_parse_scalar(text: Optional[str], minplus_algebra: bool = False) -> Optional[Any]:
    """Like :func:`parse_scalar`, returning ``None`` instead of raising when ``text`` is invalid."""

    cls = MinPlus if minplus_algebra else MaxPlus
    ok, result = cls.TryParse(None if text is None else str(text), None)
    return result if ok else None


def _as_scalar(value: Any) -> Any:
    value = unwrap(value)
    if isinstance(value, (MaxPlus, MinPlus)):
        return value
    return _scalar(value)


def is_epsilon(value: Any) -> bool:
    """Whether a max-plus or min-plus scalar is the additive zero ε."""

    return bool(_as_scalar(value).IsEpsilon)


def is_e(value: Any) -> bool:
    """Whether a max-plus or min-plus scalar is the multiplicative unit e = 0."""

    return bool(_as_scalar(value).IsE)


def is_finite(value: Any) -> bool:
    """Whether a max-plus or min-plus scalar has a finite real carrier value (neither ε nor ⊤)."""

    return bool(_as_scalar(value).IsFinite)


def is_top(value: Any) -> bool:
    """Whether a max-plus or min-plus scalar is the top element ⊤."""

    return bool(_as_scalar(value).IsTop)


def scalar_power(value: Any, exponent: float) -> Any:
    """Semiring power ``a^⊗r = r * a`` of a max-plus or min-plus scalar [BCOQ92, 3.2], [HOW06, 1.1]."""

    return _as_scalar(value).Pow(Double(float(exponent)))


def to_minplus(value: Any) -> Any:
    """Max-plus to min-plus scalar by the duality isomorphism ``x -> -x`` (ε = -∞ maps to ε = +∞) [BCOQ92, 3.2]."""

    return MinPlus.op_Explicit(_scalar(value))


def to_maxplus(value: Any) -> Any:
    """Min-plus to max-plus scalar by the duality isomorphism ``x -> -x`` (ε = +∞ maps to ε = -∞) [BCOQ92, 3.2]."""

    global _MINPLUS_TO_MAXPLUS_OP
    if _MINPLUS_TO_MAXPLUS_OP is None:
        import clr
        from System.Reflection import BindingFlags

        maxplus_type = clr.GetClrType(MaxPlus)
        for method in clr.GetClrType(MinPlus).GetMethods(BindingFlags.Public | BindingFlags.Static):
            if method.Name == "op_Explicit" and method.ReturnType == maxplus_type:
                _MINPLUS_TO_MAXPLUS_OP = method
                break
        if _MINPLUS_TO_MAXPLUS_OP is None:  # pragma: no cover - defensive
            raise RuntimeError("MinPlus -> MaxPlus explicit conversion operator not found")
    return _MINPLUS_TO_MAXPLUS_OP.Invoke(None, Array[Object]([minplus(value)]))


def approximately_equals(a: Any, b: Any, tolerance: float = TOLERANCE) -> bool:
    """Whether two scalars, vectors or matrices agree up to ``tolerance`` (``ApproximatelyEquals``)."""

    a = unwrap(a)
    b = unwrap(b)
    if isinstance(a, MaxPlus) and not isinstance(b, MaxPlus):
        b = _scalar(b)
    elif isinstance(a, MinPlus) and not isinstance(b, MinPlus):
        b = minplus(b)
    elif isinstance(a, MaxPlusVector) and not isinstance(b, MaxPlusVector):
        b = _vec(b)
    elif isinstance(a, MaxPlusMatrix) and not isinstance(b, MaxPlusMatrix):
        b = _mat(b)
    elif isinstance(a, MinPlusMatrix) and not isinstance(b, MinPlusMatrix):
        b = parse_matrix(b, minplus_algebra=True) if isinstance(b, str) else minplus_matrix(b)
    return bool(a.ApproximatelyEquals(b, Double(float(tolerance))))


def less_than_or_equal(a: Any, b: Any, tolerance: float = 0.0) -> bool:
    """Entrywise dioid partial order ``a <= b`` (``a ⊕ b = b``) on ``MaxPlusVector`` or ``MaxPlusMatrix`` [BCOQ92, 4.3]."""

    a = unwrap(a)
    b = unwrap(b)
    if isinstance(a, MaxPlusVector) and not isinstance(b, MaxPlusVector):
        b = _vec(b)
    elif isinstance(a, MaxPlusMatrix) and not isinstance(b, MaxPlusMatrix):
        b = _mat(b)
    return bool(a.LessThanOrEqual(b, Double(float(tolerance))))


# --- vectors and matrices ---------------------------------------------------------------------
def vector(values: Iterable[Number]) -> Any:
    """``MaxPlusVector`` from numbers (``None``/``-inf`` = ε) (``MaxPlusVector.FromValues``)."""

    values = list(values)
    if all(isinstance(v, (int, float)) for v in values):
        return MaxPlusVector.FromValues(Array[Double]([float(v) for v in values]))
    return MaxPlusVector(Array[MaxPlus]([_scalar(v) for v in values]))


def parse_vector(text: str) -> Any:
    """Parse a vector such as ``"[1 ε 3]"``."""

    return MaxPlusVector.Parse(str(text), None)


def epsilon_vector(length: int) -> Any:
    """Vector of ε entries."""

    return MaxPlusVector.Epsilon(Int32(length))


def unit_vector(length: int) -> Any:
    """Vector of e (= 0) entries."""

    return MaxPlusVector.Unit(Int32(length))


def basis_vector(length: int, index: int) -> Any:
    """``index``-th max-plus basis vector (e at ``index``, ε elsewhere)."""

    return MaxPlusVector.Basis(Int32(length), Int32(index))


def top_vector(length: int) -> Any:
    """Vector of ⊤ (= +∞) entries (``MaxPlusVector.Top``)."""

    return MaxPlusVector.Top(Int32(length))


def try_parse_vector(text: Optional[str]) -> Optional[Any]:
    """Like :func:`parse_vector`, returning ``None`` instead of raising when ``text`` is invalid."""

    ok, result = MaxPlusVector.TryParse(None if text is None else str(text), None)
    return result if ok else None


def vector_max(v: Any) -> Any:
    """Greatest entry ``⊕_i v_i`` of a ``MaxPlusVector`` [HOW06, Chapter 1]."""

    return _vec(v).Max()


def vector_min(v: Any) -> Any:
    """Least entry ``min_i v_i`` of a ``MaxPlusVector`` [But10, Chapter 1]."""

    return _vec(v).Min()


def with_element(v: Any, index: int, value: Number) -> Any:
    """Copy of ``v`` with entry ``index`` replaced by ``value`` (``MaxPlusVector.With``)."""

    return _vec(v).With(Int32(index), _scalar(value))


def dot(left: Any, right: Any) -> Any:
    """Max-plus inner product ``u^T ⊗ v = ⊕_i (u_i ⊗ v_i)`` [BCOQ92, 3.2], [HOW06, 1.2].

    Wraps ``MaxPlusVector.op_Multiply(left, right)`` because pythonnet cannot
    dispatch ``left * right`` between two ``MaxPlusVector`` instances.
    """

    return MaxPlusVector.op_Multiply(_vec(left), _vec(right))


def matrix(rows: Iterable[Iterable[Number]]) -> Any:
    """``MaxPlusMatrix`` from a list of rows (``None``/``-inf`` = ε)."""

    rows = [[_scalar(v) for v in row] for row in rows]
    n, m = len(rows), (len(rows[0]) if rows else 0)
    entries = Array.CreateInstance(MaxPlus, n, m)
    for i, row in enumerate(rows):
        if len(row) != m:
            raise ValueError("all rows must have the same length")
        for j, entry in enumerate(row):
            entries[i, j] = entry
    return MaxPlusMatrix(entries)


def minplus_matrix(rows: Iterable[Iterable[Number]]) -> Any:
    """``MinPlusMatrix`` from a list of rows (``None``/``+inf``/``"ε"`` = ε)."""

    rows = [
        [float(minplus(v).Value) if (v is None or isinstance(v, str)) else float(to_float(v)) for v in row]
        for row in rows
    ]
    return MinPlusMatrix(double_matrix(rows))


def parse_matrix(text: str, minplus_algebra: bool = False) -> Any:
    """Parse a matrix such as ``"[3 7; 2 ε]"`` (rows separated by ``;``)."""

    return (MinPlusMatrix if minplus_algebra else MaxPlusMatrix).Parse(str(text), None)


def try_parse_matrix(text: Optional[str], minplus_algebra: bool = False) -> Optional[Any]:
    """Like :func:`parse_matrix`, returning ``None`` instead of raising when ``text`` is invalid."""

    cls = MinPlusMatrix if minplus_algebra else MaxPlusMatrix
    ok, result = cls.TryParse(None if text is None else str(text), None)
    return result if ok else None


def identity(size: int) -> Any:
    """Max-plus identity (e on the diagonal, ε elsewhere)."""

    return MaxPlusMatrix.Identity(Int32(size))


def zero(rows: int, cols: int) -> Any:
    """Matrix of ε entries."""

    return MaxPlusMatrix.Zero(Int32(rows), Int32(cols))


def minplus_identity(size: int) -> Any:
    """Min-plus identity matrix (e = 0 on the diagonal, ε = +∞ elsewhere) [BCOQ92, 3.2]."""

    return MinPlusMatrix.Identity(Int32(size))


def minplus_zero(rows: int, cols: int) -> Any:
    """Min-plus zero matrix (all entries ε = +∞) [BCOQ92, 3.2]."""

    return MinPlusMatrix.Zero(Int32(rows), Int32(cols))


def row(a: Any, index: int) -> Any:
    """Extract row ``index`` of a ``MaxPlusMatrix`` as a ``MaxPlusVector``."""

    return unwrap(a).Row(Int32(index))


def column(a: Any, index: int) -> Any:
    """Extract column ``index`` of a ``MaxPlusMatrix`` as a ``MaxPlusVector``."""

    return unwrap(a).Column(Int32(index))


def with_entry(a: Any, row_index: int, col_index: int, value: Number) -> Any:
    """Copy of a max-plus or min-plus matrix with ``(row_index, col_index)`` replaced (``With``)."""

    a = unwrap(a)
    entry = minplus(value) if isinstance(a, MinPlusMatrix) else _scalar(value)
    return a.With(Int32(row_index), Int32(col_index), entry)


def shape(a: Any) -> Tuple[int, int]:
    """``(rows, columns)`` dimensions of a ``MaxPlusMatrix``, ``MinPlusMatrix`` or ``SemiringMatrix<T>``."""

    a = unwrap(a)
    return int(a.Rows), int(a.Columns)


def is_square(a: Any) -> bool:
    """Whether a ``MaxPlusMatrix``, ``MinPlusMatrix`` or ``SemiringMatrix<T>`` is square."""

    return bool(unwrap(a).IsSquare)


def scale(scalar: Number, target: Any) -> Any:
    """Semiring scalar multiplication ``scalar ⊗ target`` for vectors, matrices or scalars [BCOQ92, 3.2].

    Wraps the C# left scalar multiplication operators, which pythonnet cannot
    invoke via ``scalar * target``.
    """

    target = unwrap(target)
    if isinstance(target, MinPlusMatrix):
        return MinPlusMatrix.op_Multiply(minplus(scalar), target)
    if isinstance(target, MinPlus):
        return minplus(scalar) * target
    if isinstance(target, MaxPlusMatrix):
        return MaxPlusMatrix.op_Multiply(_scalar(scalar), target)
    if isinstance(target, MaxPlusVector):
        return MaxPlusVector.op_Multiply(_scalar(scalar), target)
    if isinstance(target, MaxPlus):
        return _scalar(scalar) * target
    raise TypeError(f"unsupported target type for scale: {type(target).__name__}")


def to_list(value: Any) -> List[float]:
    """Python floats of a vector."""

    return [to_float(x) for x in unwrap(value)]


def to_lists(value: Any) -> List[List[float]]:
    """Python floats of a matrix (list of rows)."""

    value = unwrap(value)
    return [[to_float(value[i, j]) for j in range(value.Columns)] for i in range(value.Rows)]


def power(a: Any, k: int) -> Any:
    """``A^⊗k`` (``A ^ k`` in C#)."""

    return unwrap(a).Power(Int32(k))


def transpose(a: Any) -> Any:
    """Transpose of a matrix."""

    return unwrap(a).Transpose()


def star(a: Any, tolerance: float = TOLERANCE) -> Any:
    """Kleene star ``A* = I ⊕ A ⊕ A² ⊕ ...`` [BCOQ92, Theorem 3.17]; ``None`` if it diverges
    (a circuit of positive weight)."""

    ok, result = unwrap(a).TryStar(None, Double(tolerance))
    return result if ok else None


def plus(a: Any, tolerance: float = TOLERANCE) -> Any:
    """``A+ = A ⊗ A*``; ``None`` if it diverges."""

    ok, result = unwrap(a).TryPlus(None, Double(tolerance))
    return result if ok else None


def solve_fixed_point(a: Any, b: Any, tolerance: float = TOLERANCE) -> Any:
    """Least solution ``x = A* b`` of ``x = A x ⊕ b`` [BCOQ92, Theorem 3.17]; ``None`` if none."""

    ok, x = MaxPlusMatrix.TrySolveFixedPoint(unwrap(a), unwrap(b), None, Double(tolerance))
    return x if ok else None


def greatest_subsolution(a: Any, b: Any) -> Any:
    """Greatest ``x`` with ``A x <= b`` (residuation ``A \\ b``) [BCOQ92, 4.4], [CG79]."""

    return unwrap(a).GreatestSubsolution(unwrap(b))


def solve_exactly(a: Any, b: Any, tolerance: float = TOLERANCE) -> Any:
    """A solution of ``A x = b`` (the greatest one) or ``None`` when none exists [But10, 3.1]."""

    ok, x = unwrap(a).TrySolveExactly(unwrap(b), None, Double(tolerance))
    return x if ok else None


def left_divide(a: Any, b: Any) -> Any:
    """Left residual ``A \\ B`` (greatest ``X`` with ``A X <= B``)."""

    return unwrap(a).LeftDivide(unwrap(b))


def right_divide(a: Any, b: Any) -> Any:
    """Right residual ``B / A`` (greatest ``X`` with ``X ⊗ A <= B``; ``a`` is the divisor) [BCOQ92, 4.4], [CG79]."""

    return unwrap(a).RightDivide(unwrap(b))


# --- spectral theory -----------------------------------------------------------------------
def eigenvalue(a: Any) -> float:
    """Max-plus eigenvalue (maximum cycle mean) by Karp's algorithm [Kar78]; ``-inf`` if acyclic."""

    return to_float(Spectral.KarpEigenvalue(unwrap(a)))


def howard(a: Any, max_iterations: int = 10_000, tolerance: float = TOLERANCE) -> Dict[str, Any]:
    """Howard policy iteration [CCGMQ98]: ``cycle_time`` (per node), ``bias``, ``policy``, ``iterations``."""

    result = Spectral.Howard(unwrap(a), HowardOptions(Int32(max_iterations), Double(tolerance)))
    return {
        "cycle_time": to_list(result.CycleTime),
        "bias": to_list(result.Bias),
        "policy": [int(p) for p in result.Policy],
        "iterations": int(result.Iterations),
    }


def cycle_time_vector(a: Any) -> List[float]:
    """Cycle-time vector ``lim x(k)/k`` of ``x(k) = A x(k-1)`` (Howard) [HOW06, Chapter 6]."""

    return to_list(Spectral.CycleTimeVector(unwrap(a), None))


def eigenvectors(a: Any, tolerance: float = TOLERANCE) -> Any:
    """Matrix whose columns generate the eigenspace (critical columns of ``(A/λ)+``) [BCOQ92, 3.7]."""

    return Spectral.Eigenvectors(unwrap(a), Double(tolerance))


def critical_graph(a: Any, tolerance: float = TOLERANCE) -> Dict[str, Any]:
    """Critical graph: ``nodes``, ``arcs`` (``(from, to)``) and strongly connected ``components``."""

    g = Spectral.CriticalGraph(unwrap(a), Double(tolerance))
    return {
        "nodes": [int(n) for n in g.Nodes],
        "arcs": [(int(x.Item1), int(x.Item2)) for x in g.Arcs],
        "components": [[int(n) for n in c] for c in g.Components],
    }


def cyclicity(a: Any, tolerance: float = TOLERANCE) -> int:
    """Cyclicity σ: ``A^(k+σ) = λ^σ A^k`` for large ``k`` [BCOQ92, Theorem 3.112]."""

    return int(Spectral.Cyclicity(unwrap(a), Double(tolerance)))


def transient(a: Any, initial_state: Any = None, max_steps: int = 10_000,
              tolerance: float = TOLERANCE) -> Dict[str, Any]:
    """Transient ``K0``, cyclicity and λ of the sequence ``A^k`` (or ``A^k x0``) [HOW06, Chapter 4]."""

    a = unwrap(a)
    if initial_state is None:
        r = Spectral.Transient(a, Int32(max_steps), Double(tolerance))
    else:
        r = Spectral.Transient(a, _vec(initial_state), Int32(max_steps), Double(tolerance))
    return {"k0": int(r.K0), "cyclicity": int(r.Cyclicity), "lambda": to_float(r.Lambda)}


def is_irreducible(a: Any) -> bool:
    """Whether the precedence graph of ``A`` is strongly connected [BCOQ92, 2.3]."""

    return bool(Spectral.IsIrreducible(unwrap(a)))


def precedence_graph(a: Any) -> Dict[str, Any]:
    """Precedence graph of ``A``: ``node_count`` and ``arcs`` ``(from, to, weight)`` (arc j -> i for A[i, j])."""

    g = PrecedenceGraph.Of(unwrap(a))
    return {
        "node_count": int(g.NodeCount),
        "arcs": [(int(x.Item1), int(x.Item2), float(x.Item3)) for x in g.Arcs],
        "strongly_connected": bool(g.IsStronglyConnected),
    }


def strongly_connected_components(a: Any) -> List[List[int]]:
    """Strongly connected components of the precedence graph (Tarjan)."""

    return [[int(n) for n in c] for c in PrecedenceGraph.Of(unwrap(a)).StronglyConnectedComponents()]


# --- linear systems ---------------------------------------------------------------------------
def _mat(value: Any) -> Any:
    value = unwrap(value)
    if isinstance(value, (MaxPlusMatrix,)):
        return value
    if isinstance(value, str):
        return parse_matrix(value)
    return matrix(value)


def _vec(value: Any) -> Any:
    value = unwrap(value)
    if isinstance(value, MaxPlusVector):
        return value
    if isinstance(value, str):
        return parse_vector(value)
    return vector(value)


def linear_system(a: Any, b: Any, c: Any) -> Any:
    """Max-plus linear system ``x(k) = A x(k-1) ⊕ B u(k)``, ``y(k) = C x(k)`` [BCOQ92, 5.2]."""

    return MaxPlusLinearSystem(_mat(a), _mat(b), _mat(c))


def simulate(system: Any, x0: Any, inputs: Iterable[Any]) -> List[Tuple[List[float], List[float]]]:
    """Trajectory ``[(x(k), y(k))]``, starting with the initial state."""

    steps = unwrap(system).Simulate(_vec(x0), net_list(MaxPlusVector, inputs, _vec))
    return [(to_list(s.Item1), to_list(s.Item2)) for s in steps]


def impulse_response(system: Any, horizon: int) -> List[Any]:
    """Markov parameters ``C A^k B`` for ``k < horizon`` [BCOQ92, 5.2]."""

    return list(unwrap(system).ImpulseResponse(Int32(horizon)))


def just_in_time_input(system: Any, desired_outputs: Iterable[Any]) -> List[List[float]]:
    """Latest inputs whose outputs do not exceed the targets (just-in-time control) [BCOQ92, 5.6]."""

    result = unwrap(system).JustInTimeInput(net_list(MaxPlusVector, desired_outputs, _vec))
    return [to_list(u) for u in result]


def series(first: Any, second: Any) -> Any:
    """Series connection: the output of ``first`` feeds ``second``."""

    return unwrap(first).Series(unwrap(second))


def parallel(first: Any, second: Any) -> Any:
    """Parallel connection (shared input, ⊕ of outputs)."""

    return unwrap(first).Parallel(unwrap(second))


def feedback(system: Any, k: Any) -> Any:
    """Output feedback ``u := u ⊕ K y``."""

    return unwrap(system).Feedback(_mat(k))


# --- timed event graphs ---------------------------------------------------------------------------
def teg_place(name: str, source: str, target: str, holding_time: float, initial_tokens: int = 0) -> Any:
    """A place of a max-plus timed event graph from transition ``source`` to ``target``."""

    return TegPlace(str(name), str(source), str(target), Double(float(holding_time)), Int32(initial_tokens))


def timed_event_graph(transitions: Iterable[str], places: Iterable[Any], inputs: Optional[Iterable[str]] = None,
                      outputs: Optional[Iterable[str]] = None) -> Any:
    """Max-plus ``TimedEventGraph`` [BCOQ92, 2.5].

    ``places`` are :func:`teg_place` values or ``(name, from, to, holding_time,
    tokens)`` tuples. ``inputs`` / ``outputs`` name the source/sink transitions
    used by :func:`to_first_order_system`.
    """

    def _place(p):
        p = unwrap(p)
        return p if isinstance(p, TegPlace) else teg_place(*p)

    return TimedEventGraph(net_list(String, transitions, str), net_list(TegPlace, places, _place),
                           None if inputs is None else net_list(String, inputs, str),
                           None if outputs is None else net_list(String, outputs, str))


def cycle_time(graph: Any) -> float:
    """Cycle time (inverse throughput) of a live, strongly connected TEG [BCOQ92, 2.5.3]."""

    return to_float(unwrap(graph).CycleTime())


def is_live(graph: Any) -> bool:
    """Whether every directed circuit of the TEG holds at least one initial token [BCOQ92, Theorem 2.38], [HOW06, Ch. 7]."""

    return bool(unwrap(graph).IsLive)


def max_initial_tokens(graph: Any) -> int:
    """Maximum initial token count across all places of the TEG (order of the implicit recurrence) [BCOQ92, 2.5.2]."""

    return int(unwrap(graph).MaxInitialTokens)


def implicit_matrices(graph: Any) -> List[Any]:
    """``[A0, A1, ...]`` of ``x(k) = ⊕_i A_i x(k-i) ⊕ ...`` (A_i collects places with i tokens)."""

    return list(unwrap(graph).ImplicitMatrices())


def input_matrices(graph: Any) -> List[Any]:
    """Input matrices ``[B0, B1, ...]`` of a TEG with input transitions."""

    return list(unwrap(graph).InputMatrices())


def output_matrix(graph: Any) -> Any:
    """Output matrix ``C`` of a TEG with output transitions."""

    return unwrap(graph).OutputMatrix()


def to_first_order_system(graph: Any) -> Any:
    """Equivalent first-order ``MaxPlusLinearSystem`` (``A = A0* A1`` after state augmentation) [BCOQ92, 2.5.2]."""

    return unwrap(graph).ToFirstOrderSystem()


# --- heaps of pieces / (max,+) automata ---------------------------------------------------------
def task(duration: float, *slots: str) -> Any:
    """A rectangular piece occupying ``slots`` for ``duration`` (``HeapPiece.Task``) [GM99]."""

    return HeapPiece.Task(Double(float(duration)), net_array(String, slots, str))


def heap_piece(lower: Dict[str, float], upper: Dict[str, float]) -> Any:
    """A general piece with lower and upper contours per slot [GM99, Section II]."""

    return HeapPiece(net_dict(String, Double, lower, key=str, value=float),
                     net_dict(String, Double, upper, key=str, value=float))


def heap_model(slots: Iterable[str], pieces: Dict[Any, Any]) -> Any:
    """Heap model: slots (resources) and one piece per event [Gau95], [GM99]."""

    return HeapModel(net_list(String, slots, str), net_dict(AbstractEvent, HeapPiece, pieces, key=unwrap, value=unwrap))


def _word(word: Iterable[Any]):
    return net_list(AbstractEvent, word, unwrap)


def height(model: Any, word: Iterable[Any], initial_contour: Any = None) -> float:
    """Height of the heap obtained by piling the pieces of ``word`` (makespan) [GM99]."""

    contour = None if initial_contour is None else _vec(initial_contour)
    return to_float(unwrap(model).Height(_word(word), contour))


def upper_contour(model: Any, word: Iterable[Any], initial_contour: Any = None) -> List[float]:
    """Upper contour (per slot) of the heap of ``word``."""

    contour = None if initial_contour is None else _vec(initial_contour)
    return to_list(unwrap(model).UpperContour(_word(word), contour))


def morphism(model: Any, event: Any) -> Any:
    """Max-plus matrix ``M(a)`` of a piece (contour update) [GM99, Section II]."""

    return unwrap(model).Morphism(unwrap(event))


def word_morphism(model: Any, word: Iterable[Any]) -> Any:
    """``M(w) = M(a_n) ... M(a_1)`` of a word."""

    return unwrap(model).WordMorphism(_word(word))


def heap_automaton(model: Any) -> Any:
    """(max,+) automaton of a heap model, for worst/best-case analysis over a DFA [Gau95]."""

    return HeapAutomaton(unwrap(model))


def worst_case_heights(automaton: Any, dfa: Any, max_length: int, initial_contour: Any = None) -> List[float]:
    """Largest heap height over words of length ``n = 0..max_length`` of ``dfa`` [Gau95, Section III]."""

    contour = None if initial_contour is None else _vec(initial_contour)
    return [to_float(h) for h in unwrap(automaton).WorstCaseHeights(unwrap(dfa), Int32(max_length), contour)]


def worst_case_growth_rate(automaton: Any, dfa: Any) -> float:
    """Asymptotic worst-case height per piece (spectral radius) [Gau95, Section IV]."""

    return to_float(unwrap(automaton).WorstCaseGrowthRate(unwrap(dfa)))


def best_case_height(automaton: Any, dfa: Any, length: int, max_words: int = 1_000_000) -> float:
    """Smallest heap height over the words of exactly ``length`` events [Gau95, Section V]."""

    return to_float(unwrap(automaton).BestCaseHeight(unwrap(dfa), Int32(length), Int64(max_words)))


def automaton_matrix(automaton: Any, dfa: Any) -> Tuple[Any, List[Tuple[Any, str]]]:
    """``(matrix, index)`` of the product (max,+) automaton; ``index`` lists (state, slot) pairs."""

    m, index = unwrap(automaton).AutomatonMatrix(unwrap(dfa), None)
    from ultrades._interop import py_value

    return m, [(py_value(x.Item1), str(x.Item2)) for x in index]


# --- min-plus and semiring matrices -----------------------------------------------------------------
def to_minplus_matrix(a: Any) -> Any:
    """Max-plus to min-plus matrix by the isomorphism ``x -> -x`` (ε = -∞ maps to ε = +∞; no transpose) [BCOQ92, 3.2]."""

    return MinPlusMatrix.op_Explicit(unwrap(a))


def to_maxplus_matrix(a: Any) -> Any:
    """Min-plus to max-plus matrix by the isomorphism ``x -> -x`` (ε = +∞ maps to ε = -∞; no transpose) [BCOQ92, 3.2]."""

    return MinPlusMatrix.op_Explicit(unwrap(a))


def has_semiring_matrix() -> bool:
    """Whether the generic ``SemiringMatrix<T>`` is available (net8.0 build only)."""

    return SemiringMatrix is not None


def _require_semiring_matrix() -> None:
    if SemiringMatrix is None:
        raise RuntimeError("SemiringMatrix<T> needs the net8.0 build of UltraDES.MaxPlus (.NET 8 or later)")


def semiring_matrix(a: Any) -> Any:
    """Generic ``SemiringMatrix<MaxPlus>`` or ``<MinPlus>`` of a specialized matrix (.NET 8+ only).

    The generic matrix supports ``+``, ``*``, ``Power`` and ``Transpose`` for any
    ``ISemiring<T>`` implementation [BCOQ92, Section 4.2].
    """

    _require_semiring_matrix()
    a = unwrap(a)
    if isinstance(a, MinPlusMatrix):
        return SemiringMatrix.FromMinPlus(a)
    return SemiringMatrix.FromMaxPlus(a)


def from_semiring_matrix(a: Any) -> Any:
    """Convert a ``SemiringMatrix<MaxPlus>`` or ``<MinPlus>`` back to its specialized matrix (.NET 8+ only) [BCOQ92, 3.2]."""

    _require_semiring_matrix()
    a = unwrap(a)
    if isinstance(a, SemiringMatrix[MaxPlus]):
        return SemiringMatrix.ToMaxPlus(a)
    if isinstance(a, SemiringMatrix[MinPlus]):
        return SemiringMatrix.ToMinPlus(a)
    raise TypeError(f"expected SemiringMatrix<MaxPlus> or SemiringMatrix<MinPlus>, got {type(a).__name__}")


def semiring_identity(size: int, minplus_algebra: bool = False) -> Any:
    """Generic ``SemiringMatrix<T>`` identity matrix over max-plus or min-plus (.NET 8+ only) [BCOQ92, 3.2]."""

    _require_semiring_matrix()
    cls = SemiringMatrix[MinPlus] if minplus_algebra else SemiringMatrix[MaxPlus]
    return cls.Identity(Int32(size))


def semiring_zero(rows: int, cols: int, minplus_algebra: bool = False) -> Any:
    """Generic ``SemiringMatrix<T>`` zero matrix over max-plus or min-plus (.NET 8+ only) [BCOQ92, 3.2]."""

    _require_semiring_matrix()
    cls = SemiringMatrix[MinPlus] if minplus_algebra else SemiringMatrix[MaxPlus]
    return cls.Zero(Int32(rows), Int32(cols))


def semiring_multiply_vector(a: Any, values: Iterable[Number]) -> List[Any]:
    """Matrix-vector product ``A ⊗ v`` for ``SemiringMatrix<MaxPlus>`` or ``<MinPlus>`` (.NET 8+ only) [BCOQ92, 3.2]."""

    _require_semiring_matrix()
    a = unwrap(a)
    if isinstance(a, SemiringMatrix[MinPlus]):
        arr = Array[MinPlus]([minplus(v) for v in values])
    elif isinstance(a, SemiringMatrix[MaxPlus]):
        arr = Array[MaxPlus]([_scalar(v) for v in values])
    else:
        raise TypeError(f"expected SemiringMatrix<MaxPlus> or SemiringMatrix<MinPlus>, got {type(a).__name__}")
    return list(a * arr)
