"""Extended UltraDES.MaxPlus 3.1.0 tests porting MaxPlusExamples.cs and Max-Plus-algebra.md."""
from __future__ import annotations

import inspect
import math

import pytest

import ultrades.automata as A
import ultrades.maxplus as mp


# --- Scalars & conventions --------------------------------------------------------------------
def test_wiki_scalars_and_generic_dot():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md scalar examples."""
    a, b = mp.maxplus(3), mp.maxplus(5)
    s = a + b
    p = a * b
    z = mp.EPSILON * a
    r = b / a

    assert s == mp.maxplus(5)
    assert p == mp.maxplus(8)
    assert z == mp.EPSILON
    assert r == mp.maxplus(2)
    assert str(mp.E) == "e"
    assert str(mp.EPSILON) == mp.MaxPlusFormat.EpsilonSymbol == "ε"
    assert str(mp.TOP) == mp.MaxPlusFormat.TopSymbol == "⊤"
    assert mp.MaxPlusFormat.UnitSymbol == "e"
    assert mp.TOLERANCE == pytest.approx(1e-9)
    assert float(mp.MaxPlusTolerance.Default) == pytest.approx(1e-9)

    # Complete-dioid convention: ε ⊗ ⊤ = ε
    assert mp.EPSILON * mp.TOP == mp.EPSILON
    assert mp.TOP * mp.EPSILON == mp.EPSILON

    # Parsing aliases documented in Max-Plus-algebra.md
    for text in ("ε", "eps", "-inf"):
        assert mp.parse_scalar(text) == mp.EPSILON
        assert mp.try_parse_scalar(text) == mp.EPSILON
    assert mp.parse_scalar("e") == mp.E
    assert mp.parse_scalar("top") == mp.TOP
    assert mp.parse_scalar("3.5") == mp.maxplus(3.5)
    assert mp.try_parse_scalar("not-a-scalar") is None
    assert mp.try_parse_scalar(None) is None

    # Min-plus dual scalar (⊕ = min, ε = +∞)
    m = mp.minplus(3)
    assert m + mp.minplus(5) == mp.minplus(3)
    assert m * mp.minplus(5) == mp.minplus(8)
    assert mp.minplus(5) / m == mp.minplus(2)
    assert mp.parse_scalar("ε", minplus_algebra=True) == mp.MINPLUS_EPSILON
    assert mp.try_parse_scalar("e", minplus_algebra=True) == mp.MINPLUS_E
    assert mp.try_parse_scalar("invalid", minplus_algebra=True) is None
    assert mp.to_float(mp.MINPLUS_EPSILON) == float("inf")
    assert mp.to_float(mp.MINPLUS_TOP) == float("-inf")

    # Generic Dot(a, b, c, d) => a * b + c * d from MaxPlusExamples.cs
    def generic_dot(x1, x2, x3, x4):
        return x1 * x2 + x3 * x4

    assert generic_dot(mp.maxplus(1), mp.maxplus(2), mp.maxplus(3), mp.maxplus(4)) == mp.maxplus(7)
    assert generic_dot(mp.minplus(1), mp.minplus(2), mp.minplus(3), mp.minplus(4)) == mp.minplus(3)


def test_scalar_predicates_power_duality_and_approx():
    """Cover IsEpsilon/IsE/IsFinite/IsTop, Pow, scalar duality and ApproximatelyEquals."""
    assert mp.is_epsilon(mp.EPSILON) and not mp.is_finite(mp.EPSILON)
    assert mp.is_e(mp.E) and mp.is_finite(mp.E)
    assert mp.is_top(mp.TOP) and not mp.is_finite(mp.TOP)
    assert mp.is_finite(mp.maxplus(4.2)) and not mp.is_e(mp.maxplus(4.2))

    assert mp.is_epsilon(mp.MINPLUS_EPSILON) and not mp.is_finite(mp.MINPLUS_EPSILON)
    assert mp.is_e(mp.MINPLUS_E) and mp.is_finite(mp.MINPLUS_E)
    assert mp.is_top(mp.MINPLUS_TOP) and not mp.is_finite(mp.MINPLUS_TOP)
    assert mp.is_finite(mp.minplus(-2.5))

    # Scalar semiring power: a^⊗r = r * a
    assert mp.scalar_power(mp.maxplus(3), 2.5) == mp.maxplus(7.5)
    assert mp.scalar_power(mp.maxplus(3), 0.0) == mp.E
    assert mp.scalar_power(mp.EPSILON, 2.0) == mp.EPSILON
    assert mp.scalar_power(mp.EPSILON, -1.0) == mp.TOP
    assert mp.scalar_power(mp.minplus(3), 2.5) == mp.minplus(7.5)

    # Scalar duality x <-> -x
    assert mp.to_minplus(mp.maxplus(3)) == mp.minplus(-3)
    assert mp.to_minplus(mp.EPSILON) == mp.MINPLUS_EPSILON
    assert mp.to_minplus(mp.E) == mp.MINPLUS_E
    assert mp.to_minplus(mp.TOP) == mp.MINPLUS_TOP

    assert mp.to_maxplus(mp.minplus(3)) == mp.maxplus(-3)
    assert mp.to_maxplus(mp.MINPLUS_EPSILON) == mp.EPSILON
    assert mp.to_maxplus(mp.MINPLUS_E) == mp.E
    assert mp.to_maxplus(mp.MINPLUS_TOP) == mp.TOP

    assert mp.approximately_equals(mp.maxplus(3.0), mp.maxplus(3.0 + 1e-11))
    assert not mp.approximately_equals(mp.maxplus(3.0), mp.maxplus(3.1), tolerance=1e-3)
    assert mp.approximately_equals(mp.minplus(3.0), mp.minplus(3.0 + 1e-11))


# --- Matrices and vectors ---------------------------------------------------------------------
def test_wiki_matrices_and_vectors():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md matrix/vector examples."""
    mat_a = mp.parse_matrix("[3 7; 2 4]")
    x0 = mp.vector([0, 0])
    x1 = mat_a * x0
    a3 = mat_a ^ 3
    rows, cols = mp.shape(mat_a)
    mat_b = mp.transpose(mp.with_entry(mat_a, 0, 1, mp.EPSILON))
    ident = mp.identity(2)

    assert x1 == mp.vector([7, 4])
    assert x1 == mp.parse_vector("[7 4]")
    assert mp.matrix([[3, 7], [2, 4]]) == mat_a
    assert (rows, cols) == (2, 2)
    assert mp.is_square(mat_a)
    assert a3 == mp.power(mat_a, 3)
    assert mp.to_lists(a3) == [[13.0, 16.0], [11.0, 13.0]]
    assert mp.to_lists(mat_b) == [[3.0, 2.0], [float("-inf"), 4.0]]
    assert ident * mat_a == mat_a

    # FromValues with -inf and an arbitrary generator
    v = mp.vector([1.5, float("-inf")])
    assert mp.to_list(v) == [1.5, float("-inf")]
    samples = [{"Time": 1.0}, {"Time": 2.0}]
    w = mp.vector(s["Time"] for s in samples)
    assert len(w) == 2
    assert mp.to_list(w) == [1.0, 2.0]

    # Additional vector & matrix helpers
    assert mp.to_list(mp.epsilon_vector(3)) == [float("-inf")] * 3
    assert mp.to_list(mp.unit_vector(3)) == [0.0, 0.0, 0.0]
    assert mp.to_list(mp.basis_vector(3, 1)) == [float("-inf"), 0.0, float("-inf")]
    assert mp.to_list(mp.top_vector(2)) == [float("inf"), float("inf")]
    assert mp.try_parse_vector("[1 ε 3]") == mp.vector([1, None, 3])
    assert mp.try_parse_vector("not a vector") is None
    assert mp.try_parse_matrix("[3 7; 2 4]") == mat_a
    assert mp.try_parse_matrix("not a matrix") is None

    vec = mp.vector([1, 5, 3])
    assert mp.vector_max(vec) == mp.maxplus(5)
    assert mp.vector_min(vec) == mp.maxplus(1)
    assert mp.with_element(vec, 1, mp.EPSILON) == mp.vector([1, None, 3])
    assert mp.dot(vec, [2, 1, 4]) == mp.maxplus(7)  # max(1+2, 5+1, 3+4) = 7

    assert mp.row(mat_a, 0) == mp.vector([3, 7])
    assert mp.column(mat_a, 1) == mp.vector([7, 4])
    assert mp.to_lists(mp.zero(2, 3)) == [[float("-inf")] * 3, [float("-inf")] * 3]
    assert not mp.is_square(mp.zero(2, 3))

    # Left scalar multiplication (wrapped via scale because pythonnet blocks s * A and s * v)
    assert mp.scale(2, mat_a) == mp.parse_matrix("[5 9; 4 6]")
    assert mp.scale(2, vec) == mp.vector([3, 7, 5])
    assert mp.scale(2, mp.maxplus(3)) == mp.maxplus(5)

    # Order and approximate equality
    assert mp.less_than_or_equal(vec, [2, 5, 4])
    assert not mp.less_than_or_equal(vec, [2, 4, 4])
    assert mp.less_than_or_equal(mat_a, [[3, 8], [2, 4]])
    assert mp.approximately_equals(vec, [1, 5, 3 + 1e-11])
    assert mp.approximately_equals(mat_a, [[3, 7], [2, 4 + 1e-11]])


# --- Min-plus and generic SemiringMatrix ------------------------------------------------------
def test_wiki_minplus_and_generic_semiring_matrix():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md min-plus & SemiringMatrix examples."""
    mat_d = mp.parse_matrix("[e 4 ε; ε e 1; 2 ε e]", minplus_algebra=True)
    shortest = mp.star(mat_d)
    assert shortest is not None
    assert mp.to_float(shortest[0, 2]) == pytest.approx(5.0)
    assert mp.to_lists(shortest) == [
        [0.0, 4.0, 5.0],
        [3.0, 0.0, 1.0],
        [2.0, 6.0, 0.0],
    ]

    # Negative circuit in min-plus diverges (TryStar -> None)
    neg_cycle = mp.minplus_matrix([["e", -2], [-1, "e"]])
    assert mp.star(neg_cycle) is None

    # Min-plus construction, identity, zero, with_entry, scale, try_parse, approx
    assert mp.minplus_matrix([["e", 4, "ε"], ["ε", "e", 1], [2, "ε", "e"]]) == mat_d
    assert mp.try_parse_matrix("[e 4 ε; ε e 1; 2 ε e]", minplus_algebra=True) == mat_d
    assert mp.try_parse_matrix("bad", minplus_algebra=True) is None
    assert mp.to_lists(mp.minplus_identity(2)) == [[0.0, float("inf")], [float("inf"), 0.0]]
    assert mp.to_lists(mp.minplus_zero(2, 2)) == [[float("inf"), float("inf")], [float("inf"), float("inf")]]
    assert mp.to_lists(mp.with_entry(mat_d, 0, 1, 10)) == [
        [0.0, 10.0, float("inf")],
        [float("inf"), 0.0, 1.0],
        [2.0, float("inf"), 0.0],
    ]
    assert mp.scale(2, mat_d) == mp.parse_matrix("[2 6 ε; ε 2 3; 4 ε 2]", minplus_algebra=True)
    assert mp.scale(2, mp.minplus(3)) == mp.minplus(5)
    assert mp.approximately_equals(mat_d, mat_d)

    # Duality (x -> -x without transposing) and real docstrings
    assert mp.to_minplus_matrix.__doc__ and "x -> -x" in mp.to_minplus_matrix.__doc__
    assert mp.to_maxplus_matrix.__doc__ and "x -> -x" in mp.to_maxplus_matrix.__doc__
    mat_a = mp.parse_matrix("[3 7; 2 4]")
    dual = mp.to_minplus_matrix(mat_a)
    assert mp.to_lists(dual) == [[-3.0, -7.0], [-2.0, -4.0]]
    assert mp.to_maxplus_matrix(dual) == mat_a

    # Generic SemiringMatrix<T> on .NET 8+
    if mp.has_semiring_matrix():
        gen_max = mp.semiring_matrix(mat_a)
        assert mp.shape(gen_max) == (2, 2)
        assert mp.is_square(gen_max)
        assert mp.from_semiring_matrix(gen_max) == mat_a
        assert mp.from_semiring_matrix(mp.power(gen_max, 2)) == mp.power(mat_a, 2)
        assert mp.from_semiring_matrix(mp.transpose(gen_max)) == mp.transpose(mat_a)
        assert mp.from_semiring_matrix(mp.semiring_identity(2)) == mp.identity(2)
        assert mp.from_semiring_matrix(mp.semiring_zero(2, 3)) == mp.zero(2, 3)
        assert mp.semiring_multiply_vector(gen_max, [0, 0]) == [mp.maxplus(7), mp.maxplus(4)]

        gen_min = mp.semiring_matrix(mat_d)
        assert mp.from_semiring_matrix(gen_min) == mat_d
        assert mp.from_semiring_matrix(mp.semiring_identity(3, minplus_algebra=True)) == mp.minplus_identity(3)
        assert mp.from_semiring_matrix(mp.semiring_zero(2, 2, minplus_algebra=True)) == mp.minplus_zero(2, 2)
        assert mp.semiring_multiply_vector(gen_min, [1, 2, 3]) == [mp.minplus(1), mp.minplus(2), mp.minplus(3)]


# --- Kleene star, linear equations and residuation -------------------------------------------
def test_wiki_kleene_star_fixed_point_and_residuation():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md Kleene star & residuation examples."""
    mat_a = mp.parse_matrix("[3 7; 2 4]")
    # Positive circuits -> Star, Plus and SolveFixedPoint diverge
    assert mp.star(mat_a) is None
    assert mp.plus(mat_a) is None
    assert mp.solve_fixed_point(mat_a, mp.vector([0, 0])) is None

    # Matrix An from MaxPlusExamples.cs (all circuits have negative weight)
    mat_an = mp.with_entry(
        mp.with_entry(
            mp.with_entry(
                mp.with_entry(mat_a, 0, 0, -1),
                1, 1, -1,
            ),
            0, 1, -2,
        ),
        1, 0, -3,
    )
    s = mp.star(mat_an)
    p = mp.plus(mat_an)
    b0 = mp.vector([0, 0])
    x = mp.solve_fixed_point(mat_an, b0)

    assert s == mp.parse_matrix("[e -2; -3 e]")
    assert p == mp.parse_matrix("[-1 -2; -3 -1]")
    assert x == mp.vector([0, 0])
    assert x == mat_an * x + b0

    # Left residuation A \ B: greatest X with A ⊗ X <= B
    rhs_left = mp.parse_matrix("[10 12; 8 9]")
    x_left = mp.left_divide(mat_a, rhs_left)
    assert mp.less_than_or_equal(mat_a * x_left, rhs_left)
    # Maximality: raising any finite entry of X breaks A ⊗ X <= B
    bumped_left = mp.with_entry(x_left, 0, 0, mp.to_float(x_left[0, 0]) + 0.1)
    assert not mp.less_than_or_equal(mat_a * bumped_left, rhs_left)

    # Right residuation B / A: greatest Y with Y ⊗ A <= B (receiver mat_a is the divisor)
    rhs_right = mp.parse_matrix("[5 6; 7 8; 9 10]")  # 3x2, mat_a is 2x2 => Y is 3x2
    y_right = mp.right_divide(mat_a, rhs_right)
    assert mp.shape(y_right) == (3, 2)
    assert mp.less_than_or_equal(y_right * mat_a, rhs_right)
    bumped_right = mp.with_entry(y_right, 0, 0, mp.to_float(y_right[0, 0]) + 0.1)
    assert not mp.less_than_or_equal(bumped_right * mat_a, rhs_right)

    # Greatest subsolution A \ b and exact solver
    b_vec = mp.vector([10, 10])
    xs = mp.greatest_subsolution(mat_a, b_vec)
    assert mp.to_list(xs) == [7.0, 3.0]
    assert mp.less_than_or_equal(mat_a * xs, b_vec)

    solvable_b = mat_a * mp.vector([1, 2])
    sol = mp.solve_exactly(mat_a, solvable_b)
    assert sol is not None
    assert mat_a * sol == solvable_b
    # Unsolvable target: row 0 requires x1 <= 0, row 1 requires max(2+x0, 4+x1) = 100 while row 0 = 0
    assert mp.solve_exactly(mat_a, mp.vector([0, 100])) is None


# --- Spectral theory --------------------------------------------------------------------------
def test_wiki_spectral_theory():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md spectral theory examples."""
    mat_a = mp.parse_matrix("[3 7; 2 4]")

    assert mp.is_irreducible(mat_a)
    lam = mp.eigenvalue(mat_a)
    assert lam == pytest.approx(4.5)  # circuit 0->1->0: (7 + 2) / 2

    h = mp.howard(mat_a)
    assert h["cycle_time"] == pytest.approx([4.5, 4.5])
    assert h["iterations"] < 10
    assert len(h["bias"]) == 2
    assert len(h["policy"]) == 2

    chi = mp.cycle_time_vector(mat_a)
    assert mp.approximately_equals(mp.vector(chi), mp.vector([4.5, 4.5]))

    vecs = mp.eigenvectors(mat_a)
    assert mp.shape(vecs)[0] == 2 and mp.shape(vecs)[1] >= 1
    v0 = mp.column(vecs, 0)
    assert mp.approximately_equals(mat_a * v0, mp.scale(lam, v0))

    cg = mp.critical_graph(mat_a)
    assert cg["nodes"] == [0, 1]
    assert set(cg["arcs"]) == {(0, 1), (1, 0)}
    assert cg["components"] == [[0, 1]]

    cyc = mp.cyclicity(mat_a)
    assert cyc == 2

    tr = mp.transient(mat_a)
    assert tr["cyclicity"] == 2
    assert tr["lambda"] == pytest.approx(4.5)
    k0 = tr["k0"]
    assert k0 >= 0
    # Periodic regime: A^(k + c) = λ^c ⊗ A^k for k >= K0
    assert mp.approximately_equals(
        mp.power(mat_a, k0 + cyc),
        mp.scale(mp.scalar_power(mp.maxplus(lam), cyc), mp.power(mat_a, k0)),
    )

    tr_vec = mp.transient(mat_a, initial_state=[0, 0])
    assert tr_vec["cyclicity"] == 2
    assert tr_vec["lambda"] == pytest.approx(4.5)

    # Precedence graph (Baccelli convention: A[i, j] is arc j -> i)
    pg = mp.precedence_graph(mat_a)
    assert pg["node_count"] == 2
    assert pg["strongly_connected"] is True
    assert set(pg["arcs"]) == {(0, 0, 3.0), (1, 0, 7.0), (0, 1, 2.0), (1, 1, 4.0)}
    assert mp.strongly_connected_components(mat_a) == [[0, 1]]

    # Reducible matrix: two SCCs with distinct eigenvalues (2 and 5)
    reducible = mp.parse_matrix("[2 ε; 1 5]")
    assert not mp.is_irreducible(reducible)
    assert mp.eigenvalue(reducible) == pytest.approx(5.0)
    assert mp.cycle_time_vector(reducible) == pytest.approx([2.0, 5.0])
    assert len(mp.strongly_connected_components(reducible)) == 2

    # Acyclic matrix has eigenvalue -inf
    acyclic = mp.parse_matrix("[ε ε; 3 ε]")
    assert math.isinf(mp.eigenvalue(acyclic)) and mp.eigenvalue(acyclic) < 0


# --- Max-plus linear systems ------------------------------------------------------------------
def test_wiki_linear_systems():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md linear system examples."""
    sys = mp.linear_system("[3 7; 2 4]", "[1; ε]", "[ε 0]")
    x0 = mp.vector([0, 0])
    u0, u1 = mp.vector([0]), mp.vector([10])

    trace = mp.simulate(sys, x0, [u0, u1])
    assert len(trace) == 3
    assert trace[0] == ([0.0, 0.0], [0.0])
    assert trace[1] == ([7.0, 4.0], [4.0])
    assert trace[2] == ([11.0, 9.0], [9.0])

    # Markov parameters H_m = C A^m B
    h = mp.impulse_response(sys, 5)
    assert len(h) == 5
    mat_a, mat_b, mat_c = sys.A, sys.B, sys.C
    for m, hm in enumerate(h):
        expected = mat_c * mp.power(mat_a, m) * mat_b
        assert hm == expected

    # Just-in-time inputs: latest u(0), u(1) with y(k) <= z(k) from x(0) = ε
    z1, z2 = mp.vector([20]), mp.vector([30])
    u_jit = mp.just_in_time_input(sys, [z1, z2])
    assert len(u_jit) == 2
    assert u_jit[0] == [27.0]
    assert u_jit[1] == [float("inf")]  # u(1) does not affect y(1) or y(2) through C=[ε e], B=[1; ε]
    # Verify outputs stay <= desired targets (replace ⊤ with an arbitrary finite late time)
    sim_jit = mp.simulate(sys, mp.epsilon_vector(2), [[27.0], [0.0]])
    assert sim_jit[1][1][0] <= 20.0
    assert sim_jit[2][1][0] == pytest.approx(30.0)

    # Series, parallel and feedback interconnections
    delay1 = mp.linear_system("[ε]", "[2]", "[0]")
    delay2 = mp.linear_system("[ε]", "[3]", "[0]")
    ser = mp.series(delay1, delay2)
    par = mp.parallel(delay1, delay2)
    fb = mp.feedback(delay1, "[1]")

    assert ser.StateCount == 2 and ser.InputCount == 1 and ser.OutputCount == 1
    assert par.StateCount == 2 and par.InputCount == 1 and par.OutputCount == 1
    assert fb.StateCount == 1 and fb.InputCount == 1 and fb.OutputCount == 1
    # Feedback gives A_fb = A ⊕ B K C = ε ⊕ (2 ⊗ 1 ⊗ 0) = 3
    assert fb.A == mp.matrix([[3]])
    # Series cascade delays by 2 then 3 over two steps: y(2) = u(0) + 5
    ser_trace = mp.simulate(ser, mp.epsilon_vector(2), [[10], [float("-inf")]])
    assert ser_trace[2][1] == [15.0]
    # Parallel output is max of both delays: max(2 + u, 3 + u) = 3 + u
    par_trace = mp.simulate(par, mp.epsilon_vector(2), [[10]])
    assert par_trace[1][1] == [13.0]


# --- Timed event graphs -----------------------------------------------------------------------
def test_wiki_timed_event_graph():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md TEG examples."""
    teg = mp.timed_event_graph(
        transitions=["t1", "t2"],
        places=[
            mp.teg_place("p12", "t1", "t2", holding_time=3, initial_tokens=0),
            mp.teg_place("p21", "t2", "t1", holding_time=2, initial_tokens=1),
        ],
        inputs=None,
        outputs=["t2"],
    )

    assert mp.is_live(teg) is True
    assert mp.max_initial_tokens(teg) == 1
    am = mp.implicit_matrices(teg)
    assert len(am) == 2
    assert mp.to_lists(am[0]) == [[float("-inf"), float("-inf")], [3.0, float("-inf")]]
    assert mp.to_lists(am[1]) == [[float("-inf"), 2.0], [float("-inf"), float("-inf")]]
    assert mp.to_lists(mp.output_matrix(teg)) == [[float("-inf"), 0.0]]

    fsys = mp.to_first_order_system(teg)
    assert mp.eigenvalue(fsys.A) == pytest.approx(5.0)
    assert mp.cycle_time(teg) == pytest.approx(5.0)  # (3 + 2) / 1

    # TEG with an external input transition exercising input_matrices
    teg_io = mp.timed_event_graph(
        transitions=["t1", "t2"],
        places=[
            mp.teg_place("pin", "u", "t1", holding_time=1, initial_tokens=0),
            mp.teg_place("p12", "t1", "t2", holding_time=3, initial_tokens=0),
            mp.teg_place("p21", "t2", "t1", holding_time=2, initial_tokens=1),
        ],
        inputs=["u"],
        outputs=["t2"],
    )
    bm = mp.input_matrices(teg_io)
    assert len(bm) == 2
    assert mp.to_lists(bm[0]) == [[1.0], [float("-inf")]]
    assert mp.to_first_order_system(teg_io).InputCount == 1

    # Non-live TEG: 0-token circuit t1 -> t2 -> t1
    dead_teg = mp.timed_event_graph(
        transitions=["t1", "t2"],
        places=[
            mp.teg_place("p12", "t1", "t2", holding_time=1, initial_tokens=0),
            mp.teg_place("p21", "t2", "t1", holding_time=1, initial_tokens=0),
        ],
    )
    assert mp.is_live(dead_teg) is False


# --- Heaps of pieces and heap automata --------------------------------------------------------
def test_wiki_heaps_of_pieces_and_heap_automaton():
    """Port of MaxPlusExamples.cs and Max-Plus-algebra.md heaps-of-pieces examples."""
    ea = A.event("a", controllable=True)
    eb = A.event("b", controllable=True)
    model = mp.heap_model(
        ["r1", "r2"],
        {
            ea: mp.task(1, "r1"),
            eb: mp.task(2, "r1", "r2"),
        },
    )

    assert mp.height(model, [ea, eb]) == pytest.approx(3.0)
    assert mp.upper_contour(model, [ea, eb]) == [3.0, 3.0]
    assert mp.height(model, [ea, eb], initial_contour=[2, 0]) == pytest.approx(5.0)
    assert mp.word_morphism(model, [ea, eb]) == mp.morphism(model, eb) * mp.morphism(model, ea)

    # Custom non-rectangular HeapPiece with explicit lower/upper contours
    custom = mp.heap_piece({"r1": 0.0, "r2": 1.0}, {"r1": 2.0, "r2": 4.0})
    custom_model = mp.heap_model(["r1", "r2"], {ea: custom})
    assert mp.height(custom_model, [ea]) == pytest.approx(4.0)
    assert mp.upper_contour(custom_model, [ea]) == [2.0, 4.0]

    # Single-state DFA generating {a, b}* from MaxPlusExamples.cs
    st = A.state("s", marked=True)
    g = A.dfa([(st, ea, st), (st, eb, st)], st, "G")
    heaps = mp.heap_automaton(model)

    worst = mp.worst_case_heights(heaps, g, max_length=10)
    assert worst == [2.0 * k for k in range(11)]
    assert mp.worst_case_growth_rate(heaps, g) == pytest.approx(2.0)
    assert mp.best_case_height(heaps, g, length=6) == pytest.approx(6.0)

    mat, idx = mp.automaton_matrix(heaps, g)
    assert mp.eigenvalue(mat) == pytest.approx(2.0)
    assert idx == [(st, "r1"), (st, "r2")]


def test_error_handling_and_exported_types():
    """Verify validation errors and exported C# helper types."""
    with pytest.raises(ValueError):
        mp.matrix([[1, 2], [3]])
    with pytest.raises(TypeError):
        mp.scale(2, object())
    if mp.has_semiring_matrix():
        with pytest.raises(TypeError):
            mp.from_semiring_matrix(mp.identity(2))
        with pytest.raises(TypeError):
            mp.semiring_multiply_vector(mp.identity(2), [0, 0])

    opts = mp.HowardOptions(50, 1e-12)
    assert opts.MaxIterations == 50
    assert opts.Tolerance == pytest.approx(1e-12)
    res = mp.Spectral.Howard(mp.parse_matrix("[3 7; 2 4]"), opts)
    assert isinstance(res, mp.HowardResult)
    assert mp.to_list(res.CycleTime) == pytest.approx([4.5, 4.5])


# --- API completeness & metadata guard --------------------------------------------------------
def test_all_public_functions_documented_typed_and_exported():
    """Every public function defined in ultrades.maxplus has __all__, annotations, and a docstring."""
    public_funcs = {
        name: fn
        for name, fn in inspect.getmembers(mp, inspect.isfunction)
        if fn.__module__ == mp.__name__ and not name.startswith("_")
    }
    assert len(public_funcs) >= 90
    for name, fn in public_funcs.items():
        assert name in mp.__all__, f"{name} missing from ultrades.maxplus.__all__"
        assert fn.__doc__ and fn.__doc__.strip(), f"{name} missing docstring"
        sig = inspect.signature(fn)
        assert sig.return_annotation is not inspect.Signature.empty, f"{name} missing return annotation"
        for param_name, param in sig.parameters.items():
            assert param.annotation is not inspect.Parameter.empty, f"{name}({param_name}) missing annotation"

    # Every public function defined in ultrades.maxplus is exercised by this test file
    source = inspect.getsource(inspect.getmodule(test_all_public_functions_documented_typed_and_exported))
    missing = sorted(name for name in public_funcs if f"mp.{name}(" not in source)
    assert not missing, f"Public functions not called in test_maxplus_extra_310.py: {missing}"
