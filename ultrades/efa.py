"""Extended finite automata (EFA) with bounded integer variables.

Wraps ``UltraDES.Efa`` (added in UltraDES 3.0.1, with the transition-system
view ``EfaTransitionSystem``/``EfaConfiguration`` and the DFA <-> EFA
conversions added in 3.1.0). An EFA is an automaton whose transitions carry a
guard over bounded integer (or Boolean) variables and updates of those
variables, following Skoldstam, Akesson and Fabian [SAF07]. A ``EfaSystem``
groups plant and specification EFAs, shared variables, state invariants,
event conditions and marking conditions, and offers two synthesis routes:

* explicit flattening into automata followed by the monolithic supervisor of
  Ramadge and Wonham [RW87] (:func:`flatten`, :func:`flattened_supervisor`);
* symbolic BDD synthesis (:func:`symbolic_supervisor`) on the CIF engine of
  Thuijsman, Hendriks and Reniers [THR24], implementing the EFA fixpoint of
  Ouedraogo, Kumar, Malik and Akesson [OKMA11], with one readable guard per
  controllable event (:func:`guards`, :func:`get_guard`) extracted following
  Miremadi, Akesson and Lennartson [MAL08].

Expressions are built with Python operators on :class:`Expr` values
(``count < 2``, ``(x >= 1) & ~busy``, ``x + 1``); use :meth:`Expr.eq` and
:meth:`Expr.ne` for equality, because ``==`` keeps its Python meaning.

``DiscreteClock`` (:func:`discrete_clock`) counts ``tick`` events in a variable,
which gives a compact symbolic encoding of Brandin-Wonham timed DES [BW94]
(see also :mod:`ultrades.timed`).

References:
    [SAF07] M. Skoldstam, K. Akesson and M. Fabian, "Modeling of discrete
    event systems using finite automata with variables", CDC 2007.
    doi:10.1109/CDC.2007.4434894
    [MAL08] S. Miremadi, K. Akesson and B. Lennartson, "Extraction and
    representation of a supervisor using guards in extended finite automata",
    WODES 2008, 193-199. doi:10.1109/WODES.2008.4605944
    [OKMA11] L. Ouedraogo, R. Kumar, R. Malik and K. Akesson, "Nonblocking and
    safe control of discrete-event systems modeled as extended finite automata",
    IEEE T-ASE 8(3), 560-569, 2011. doi:10.1109/TASE.2011.2124457
    [RW87] P. J. Ramadge and W. M. Wonham, "Supervisory Control of a Class of
    Discrete Event Processes", SIAM J. Control Optim. 25(1), 1987.
    doi:10.1137/0325013
    [THR24] S. B. Thuijsman, D. Hendriks and M. A. Reniers, "Reducing the
    computational effort of symbolic supervisor synthesis", DEDS 34, 2024.
    doi:10.1007/s10626-024-00403-4
    [BW94] B. A. Brandin and W. M. Wonham, "Supervisory control of timed
    discrete-event systems", IEEE TAC 39(2), 329-342, 1994.
    doi:10.1109/9.272327
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple, Union

from ultrades._interop import Int32, net_array, net_dict, net_list, py_value, to_list, unwrap
from ultrades._common import big_integer

from System import Boolean, String  # noqa: E402
from UltraDES import AbstractEvent, DeterministicFiniteAutomaton  # noqa: E402
from UltraDES.Efa import (  # noqa: E402
    DiscreteClock,
    EfaConfiguration,
    EfaExpression,
    EfaExpressionKind,
    EfaOperator,
    EfaRole,
    EfaState,
    EfaSystem,
    EfaTransitionSystem,
    EfaUpdate,
    EfaVariable,
    ExtendedFiniteAutomaton,
)

__all__ = [
    "DEFAULT_TICK",
    "EfaExpressionKind",
    "EfaOperator",
    "EfaRole",
    "Expr",
    "FALSE",
    "TRUE",
    "Var",
    "add_event_condition",
    "add_events",
    "add_marking_condition",
    "add_plant",
    "add_specification",
    "add_state_invariant",
    "add_tick_self_loops",
    "add_transition",
    "add_variable",
    "allowed_state_count",
    "allowed_states",
    "and_",
    "assign",
    "at",
    "at_any",
    "boolean_variable",
    "cif_supervisor",
    "clock_advance",
    "clock_at_least",
    "clock_at_most",
    "clock_reset",
    "clock_variable",
    "configuration",
    "configuration_location",
    "configuration_value",
    "configuration_values",
    "constant",
    "controllable_events",
    "deconstruct_transition",
    "decrement",
    "discrete_clock",
    "div_",
    "efa",
    "efa_state",
    "efa_system",
    "equal_to",
    "equivalent",
    "evaluate",
    "events",
    "flatten",
    "flattened_supervisor",
    "forbidden_state_count",
    "forbidden_states",
    "from_automata",
    "from_automaton",
    "from_cif",
    "get_guard",
    "guard",
    "guard_expression",
    "guard_holds",
    "guard_is_always_false",
    "guard_is_always_true",
    "guard_objects",
    "guards",
    "if_then_else",
    "implies",
    "in_",
    "increment",
    "index_of_location",
    "initial_state",
    "is_allowed",
    "is_enabled",
    "is_marked_location",
    "is_reachable",
    "location_of",
    "max_",
    "min_",
    "mod_",
    "not_",
    "not_equal_to",
    "or_",
    "referenced_automata",
    "referenced_variables",
    "role_of",
    "state_space_size",
    "state_values",
    "supervisor_statistics",
    "supervisor_to_automaton",
    "symbolic_supervisor",
    "synthesis_statistics",
    "system_configuration",
    "to_cif",
    "to_efa_state",
    "transition_system",
    "validate",
    "variable",
    "variables",
]


def _expr(value: Any) -> Any:
    """C# ``EfaExpression`` for an :class:`Expr`, a C# expression, an int or a bool."""

    value = unwrap(value)
    if isinstance(value, bool):
        return EfaExpression.Constant(Boolean(value))
    if isinstance(value, int):
        return EfaExpression.Constant(Int32(value))
    return value


class Expr:
    """Python operators over an ``UltraDES.Efa.EfaExpression``.

    Arithmetic: ``+ - * // % -x``; comparisons: ``< <= > >=`` and the methods
    :meth:`eq`/:meth:`ne`; Boolean: ``& | ~``. Integers and Booleans are
    promoted to constants. ``str(expr)`` is the readable form used by the
    symbolic guards.
    """

    __slots__ = ("_expr",)

    def __init__(self, expression: Any):
        self._expr = _expr(expression)

    def _to_csharp(self):
        return self._expr

    def _bin(self, name: str, other: Any, reverse: bool = False) -> "Expr":
        left, right = (_expr(other), self._expr) if reverse else (self._expr, _expr(other))
        return Expr(getattr(EfaExpression, name)(left, right))

    def __add__(self, other): return self._bin("op_Addition", other)
    def __radd__(self, other): return self._bin("op_Addition", other, True)
    def __sub__(self, other): return self._bin("op_Subtraction", other)
    def __rsub__(self, other): return self._bin("op_Subtraction", other, True)
    def __mul__(self, other): return self._bin("op_Multiply", other)
    def __rmul__(self, other): return self._bin("op_Multiply", other, True)
    def __floordiv__(self, other): return Expr(EfaExpression.Div(self._expr, _expr(other)))
    def __rfloordiv__(self, other): return Expr(EfaExpression.Div(_expr(other), self._expr))
    def __mod__(self, other): return Expr(EfaExpression.Mod(self._expr, _expr(other)))
    def __rmod__(self, other): return Expr(EfaExpression.Mod(_expr(other), self._expr))
    def __neg__(self): return Expr(EfaExpression.op_UnaryNegation(self._expr))
    def __lt__(self, other): return self._bin("op_LessThan", other)
    def __le__(self, other): return self._bin("op_LessThanOrEqual", other)
    def __gt__(self, other): return self._bin("op_GreaterThan", other)
    def __ge__(self, other): return self._bin("op_GreaterThanOrEqual", other)
    def __and__(self, other): return self._bin("op_BitwiseAnd", other)
    def __rand__(self, other): return self._bin("op_BitwiseAnd", other, True)
    def __or__(self, other): return self._bin("op_BitwiseOr", other)
    def __ror__(self, other): return self._bin("op_BitwiseOr", other, True)
    def __invert__(self): return Expr(EfaExpression.op_LogicalNot(self._expr))

    def eq(self, other: Any) -> "Expr":
        """Equality predicate ``self = other``."""

        return Expr(self._expr.EqualTo(_expr(other)))

    def ne(self, other: Any) -> "Expr":
        """Inequality predicate ``self != other``."""

        return Expr(self._expr.NotEqualTo(_expr(other)))

    def isin(self, values: Iterable[int]) -> "Expr":
        """Membership predicate ``self in {values}``."""

        return Expr(self._expr.In(net_list(Int32, values, lambda v: Int32(int(v)))))

    @property
    def is_boolean(self) -> bool:
        """Whether this expression evaluates to a Boolean predicate."""

        return bool(self._expr.IsBoolean)

    @property
    def kind(self) -> str:
        """AST node kind name (``EfaExpression.Kind``)."""

        return str(self._expr.Kind)

    @property
    def operator(self) -> Optional[str]:
        """Operator name for unary and binary nodes (``EfaExpression.Operator``), else ``None``."""

        if self._expr.Kind in (EfaExpressionKind.Unary, EfaExpressionKind.Binary):
            return str(self._expr.Operator)
        return None

    @property
    def value(self) -> int:
        """Integer value of a constant node (0 or 1 for Booleans)."""

        return int(self._expr.Value)

    @property
    def automaton(self) -> Any:
        """Automaton referenced by a location node, or ``None``."""

        return self._expr.Automaton

    @property
    def operands(self) -> List["Expr"]:
        """Child expressions of this node (empty for leaves)."""

        return [Expr(op) for op in self._expr.Operands]

    @property
    def values(self) -> List[int]:
        """Sorted integer membership set for a ``Membership`` node (empty otherwise)."""

        return [int(v) for v in self._expr.Values]

    def referenced_variables(self) -> List["Var"]:
        """Variables referenced by this expression, in order of first occurrence."""

        return [Var(v) for v in self._expr.ReferencedVariables()]

    def referenced_automata(self) -> List[Any]:
        """Automata whose location this expression refers to, in order of first occurrence."""

        return list(self._expr.ReferencedAutomata())

    def __bool__(self):
        raise TypeError("an EFA expression has no truth value; use & | ~ instead of and/or/not")

    def __eq__(self, other: Any) -> bool:
        return bool(self._expr.Equals(unwrap(other)))

    def __hash__(self):
        return int(self._expr.GetHashCode())

    def __repr__(self):
        return f"Expr({self._expr})"

    def __str__(self):
        return str(self._expr)


class Var(Expr):
    """A bounded integer (or Boolean) EFA variable; behaves as an :class:`Expr`."""

    __slots__ = ()

    @property
    def variable(self) -> Any:
        return self._expr

    @property
    def name(self) -> str:
        return str(self._expr.Name)

    @property
    def lower(self) -> int:
        return int(self._expr.Lower)

    @property
    def upper(self) -> int:
        return int(self._expr.Upper)

    @property
    def initial_value(self) -> int:
        return int(self._expr.InitialValue)

    @property
    def domain_size(self) -> int:
        """Number of values in ``[lower, upper]`` (``EfaVariable.DomainSize``)."""

        return int(self._expr.DomainSize)

    @property
    def marked_values(self) -> Optional[List[int]]:
        """Sorted marked values, or ``None`` when every value in the domain is marked."""

        raw = self._expr.MarkedValues
        return None if raw is None else [int(v) for v in raw]

    def is_marked_value(self, value: int) -> bool:
        """Whether ``value`` is a marked value of this variable (``EfaVariable.IsMarkedValue``)."""

        return bool(self._expr.IsMarkedValue(Int32(int(value))))

    def increment(self, amount: int = 1):
        """Update ``var := var + amount`` (saturation is not implied; guards must keep it in range)."""

        return self._expr.Increment(Int32(amount))

    def decrement(self, amount: int = 1):
        """Update ``var := var - amount``."""

        return self._expr.Decrement(Int32(amount))

    def assign(self, value: Any):
        """Update ``var := value`` (an int, a bool or an expression)."""

        return self._expr.Assign(_expr(value))

    def describe(self) -> str:
        """Readable declaration (``EfaVariable.Describe``)."""

        return str(self._expr.Describe())

    def __repr__(self):
        return f"Var({self.describe()})"


#: Constant predicates.
TRUE = Expr(getattr(EfaExpression, "True"))
FALSE = Expr(getattr(EfaExpression, "False"))

#: Default ``tick`` event of :func:`discrete_clock`.
DEFAULT_TICK = py_value(DiscreteClock.DefaultTick)


def variable(name: str, lower: int, upper: int, initial: int, marked: Optional[Iterable[int]] = None) -> Var:
    """Bounded integer variable ``lower <= name <= upper`` with an initial value.

    ``marked`` lists the values allowed in marked states (all values when omitted).
    """

    values = None if marked is None else net_list(Int32, marked, lambda v: Int32(int(v)))
    return Var(EfaVariable(str(name), Int32(lower), Int32(upper), Int32(initial), values))


def boolean_variable(name: str, initial: bool, marked: Optional[Iterable[bool]] = None) -> Var:
    """Boolean variable (domain {false, true})."""

    values = None if marked is None else net_list(Boolean, marked, lambda v: Boolean(bool(v)))
    return Var(EfaVariable.Boolean(str(name), Boolean(bool(initial)), values))


def constant(value: Union[int, bool]) -> Expr:
    """Integer or Boolean constant."""

    return Expr(value)


def _exprs(values: Iterable[Any]):
    return net_array(EfaExpression, values, _expr)


def and_(*operands: Any) -> Expr:
    """Conjunction of predicates."""

    return Expr(EfaExpression.And(_exprs(operands)))


def or_(*operands: Any) -> Expr:
    """Disjunction of predicates."""

    return Expr(EfaExpression.Or(_exprs(operands)))


def not_(operand: Any) -> Expr:
    """Negation of a predicate."""

    return Expr(EfaExpression.Not(_expr(operand)))


def implies(left: Any, right: Any) -> Expr:
    """Implication ``left => right``."""

    return Expr(EfaExpression.Implies(_expr(left), _expr(right)))


def equivalent(left: Any, right: Any) -> Expr:
    """Equivalence ``left <=> right``."""

    return Expr(EfaExpression.Equivalent(_expr(left), _expr(right)))


def if_then_else(condition: Any, when_true: Any, when_false: Any) -> Expr:
    """Conditional expression."""

    return Expr(EfaExpression.IfThenElse(_expr(condition), _expr(when_true), _expr(when_false)))


def min_(left: Any, right: Any) -> Expr:
    """Minimum of two integer expressions."""

    return Expr(EfaExpression.Min(_expr(left), _expr(right)))


def max_(left: Any, right: Any) -> Expr:
    """Maximum of two integer expressions."""

    return Expr(EfaExpression.Max(_expr(left), _expr(right)))


def div_(left: Any, right: Any) -> Expr:
    """Truncating integer division ``left div right`` (toward zero, as in CIF)."""

    return Expr(EfaExpression.Div(_expr(left), _expr(right)))


def mod_(left: Any, right: Any) -> Expr:
    """Integer remainder ``left mod right``."""

    return Expr(EfaExpression.Mod(_expr(left), _expr(right)))


def equal_to(left: Any, right: Any) -> Expr:
    """Equality predicate ``left = right`` (``EfaExpression.EqualTo``)."""

    return Expr(_expr(left).EqualTo(_expr(right)))


def not_equal_to(left: Any, right: Any) -> Expr:
    """Inequality predicate ``left != right`` (``EfaExpression.NotEqualTo``)."""

    return Expr(_expr(left).NotEqualTo(_expr(right)))


def in_(expression: Any, values: Iterable[int]) -> Expr:
    """Membership predicate ``expression in {values}``."""

    return Expr(expression).isin(values)


def location_of(automaton: Any) -> Expr:
    """Integer expression for the current location index of ``automaton`` [SAF07].

    Wraps ``EfaExpression.LocationOf``; indices match declaration order in
    ``automaton.Locations``.
    """

    return Expr(EfaExpression.LocationOf(unwrap(automaton)))


def referenced_variables(expression: Any) -> List[Var]:
    """Variables referenced by ``expression``, in order of first occurrence."""

    return [Var(v) for v in _expr(expression).ReferencedVariables()]


def referenced_automata(expression: Any) -> List[Any]:
    """Automata whose location ``expression`` refers to, in order of first occurrence."""

    return list(_expr(expression).ReferencedAutomata())


def increment(var: Any, amount: int = 1):
    """Update ``var := var + amount``."""

    return unwrap(var).Increment(Int32(amount))


def decrement(var: Any, amount: int = 1):
    """Update ``var := var - amount``."""

    return unwrap(var).Decrement(Int32(amount))


def assign(var: Any, value: Any):
    """Update ``var := value``."""

    return unwrap(var).Assign(_expr(value))


def efa(name: str, locations: Iterable[str], initial: str, marked: Iterable[str] = ()) -> Any:
    """Create an ``ExtendedFiniteAutomaton`` with named locations [SAF07]."""

    return ExtendedFiniteAutomaton(str(name), net_list(String, locations, str), str(initial),
                                   net_list(String, marked, str))


def add_transition(automaton: Any, source: str, event: Any, target: str, guard: Any = None,
                   updates: Iterable[Any] = ()) -> Any:
    """Add an edge ``source --event[guard]/updates--> target``; returns the automaton.

    ``guard`` is a predicate (:class:`Expr`, bool or C# expression); ``updates``
    are ``EfaUpdate`` values such as ``x.increment()`` or ``x.assign(0)``.
    """

    automaton = unwrap(automaton)
    return automaton.AddTransition(str(source), unwrap(event), str(target),
                                   None if guard is None else _expr(guard),
                                   net_array(EfaUpdate, updates, unwrap))


def add_events(automaton: Any, *events: Any) -> Any:
    """Add ``events`` to the alphabet of ``automaton`` without transitions [SAF07].

    Wraps ``ExtendedFiniteAutomaton.AddEvents`` so the automaton blocks those
    events in synchronous composition. Accepts ``add_events(m, e1, e2)`` or
    ``add_events(m, [e1, e2])``. Returns the automaton.
    """

    if (
        len(events) == 1
        and not isinstance(events[0], (AbstractEvent, str, bytes))
        and not hasattr(events[0], "_to_csharp")
        and hasattr(events[0], "__iter__")
    ):
        items = events[0]
    else:
        items = events
    return unwrap(automaton).AddEvents(net_array(AbstractEvent, items, unwrap))


def is_marked_location(automaton: Any, location: str) -> bool:
    """Whether ``location`` is a marked location of ``automaton``."""

    return bool(unwrap(automaton).IsMarked(str(location)))


def index_of_location(automaton: Any, location: str) -> int:
    """Index of ``location`` in ``automaton.Locations``, or ``-1`` if absent."""

    return int(unwrap(automaton).IndexOfLocation(str(location)))


def deconstruct_transition(transition: Any, full: bool = False) -> Tuple[Any, ...]:
    """Deconstruct an ``EfaTransition`` (3.1.0 ``EfaTransition.Deconstruct``).

    Returns ``(source, event, target)`` by default, or
    ``(source, event, target, guard, updates)`` when ``full=True`` (with
    ``event`` wrapped via :func:`ultrades._interop.py_value` and ``guard`` as
    an :class:`Expr`).
    """

    transition = unwrap(transition)
    if full:
        src, trig, dst, grd, upds = transition.Deconstruct(None, None, None, None, None)
        return str(src), py_value(trig), str(dst), Expr(grd), list(upds)
    src, trig, dst = transition.Deconstruct(None, None, None)
    return str(src), py_value(trig), str(dst)


def from_automaton(automaton: Any, name: Optional[str] = None) -> Any:
    """Convert a ``DeterministicFiniteAutomaton`` into a variable-free EFA [SAF07].

    Wraps ``DeterministicFiniteAutomaton.ToExtendedFiniteAutomaton`` (3.1.0).
    """

    return unwrap(automaton).ToExtendedFiniteAutomaton(name)


def at(automaton: Any, location: str) -> Expr:
    """Predicate ``automaton is at location`` (``ExtendedFiniteAutomaton.At``)."""

    return Expr(unwrap(automaton).At(str(location)))


def at_any(automaton: Any, *locations: str) -> Expr:
    """Predicate ``automaton is at one of locations``."""

    return Expr(unwrap(automaton).AtAny(net_array(String, locations, str)))


def efa_system(plants: Iterable[Any] = (), specifications: Iterable[Any] = (),
               variables: Iterable[Any] = ()) -> Any:
    """Create an ``EfaSystem`` from plant and specification EFAs (variables are added
    automatically when referenced; list extra ones in ``variables``)."""

    system = EfaSystem()
    for plant in plants:
        system = system.AddPlant(unwrap(plant))
    for spec in specifications:
        system = system.AddSpecification(unwrap(spec))
    for var in variables:
        system = system.AddVariable(unwrap(var))
    return system


def _role(role: Union[str, Any]):
    if isinstance(role, str):
        return {"plant": EfaRole.Plant, "specification": EfaRole.Specification,
                "spec": EfaRole.Specification}[role.lower()]
    return role


def add_plant(system: Any, automaton: Any) -> Any:
    """Add a plant EFA; returns the system."""

    return unwrap(system).AddPlant(unwrap(automaton))


def add_specification(system: Any, automaton: Any) -> Any:
    """Add a specification EFA; returns the system."""

    return unwrap(system).AddSpecification(unwrap(automaton))


def add_variable(system: Any, var: Any) -> Any:
    """Declare a variable in the system; returns the system."""

    return unwrap(system).AddVariable(unwrap(var))


def add_state_invariant(system: Any, role: str, predicate: Any) -> Any:
    """State invariant that must hold in every state (``role``: ``"plant"`` or ``"specification"``)."""

    return unwrap(system).AddStateInvariant(_role(role), _expr(predicate))


def add_event_condition(system: Any, role: str, event: Any, predicate: Any) -> Any:
    """Condition under which ``event`` may occur (an extra guard on every edge of ``event``)."""

    return unwrap(system).AddEventCondition(_role(role), unwrap(event), _expr(predicate))


def add_marking_condition(system: Any, predicate: Any) -> Any:
    """Extra condition for a state to be marked."""

    return unwrap(system).AddMarkingCondition(_expr(predicate))


def state_space_size(system: Any) -> int:
    """Upper bound on the number of states (product of locations and variable domains)."""

    return big_integer(unwrap(system).StateSpaceSize)


def role_of(system: Any, var: Any) -> str:
    """Supervisory role of ``var`` in ``system`` (``"Plant"`` or ``"Specification"``) [OKMA11].

    A variable is a plant variable when a plant assigns it (or nobody assigns it
    and a plant reads it); otherwise it is a specification variable.
    """

    return str(unwrap(system).RoleOf(unwrap(var)))


def validate(system: Any) -> None:
    """Validate an ``EfaSystem`` (unique names, locations, roles, shared updates) [SAF07].

    Raises a .NET ``ArgumentException`` if the system is malformed, or
    ``NotSupportedException`` on unsupported partial shared-variable updates.
    """

    unwrap(system).Validate()


def variables(system: Any) -> List[Var]:
    """Variables of an ``EfaSystem`` or ``EfaTransitionSystem``, as :class:`Var` values."""

    return [Var(v) for v in unwrap(system).Variables]


def events(model: Any) -> List[Any]:
    """Events of an ``EfaSystem``, ``ExtendedFiniteAutomaton`` or ``EfaTransitionSystem``."""

    model = unwrap(model)
    if isinstance(model, EfaSystem):
        return to_list(model.Events)
    return to_list(model.Alphabet)


def flatten(model: Any, max_states: int = 1_000_000):
    """Flatten an EFA into a DFA, or an ``EfaSystem`` into ``(plant, specification)`` DFAs [SAF07]."""

    model = unwrap(model)
    result = model.Flatten(Int32(max_states))
    if isinstance(model, EfaSystem):
        return result.Item1, result.Item2
    return result


def flattened_supervisor(system: Any, nonblocking: bool = True, max_states: int = 1_000_000):
    """Monolithic supervisor [RW87] of the flattened system (a DFA)."""

    return unwrap(system).FlattenedMonolithicSupervisor(Boolean(bool(nonblocking)), Int32(max_states))


def symbolic_supervisor(system: Any, options: Any = None):
    """Symbolic (BDD) supervisor of an ``EfaSystem`` [THR24]; returns ``EfaSymbolicSupervisor``.

    ``options`` is an ``UltraDES.Symbolic.SymbolicSynthesisOptions`` (see
    :mod:`ultrades.symbolic`) or ``None`` for the defaults.
    """

    return unwrap(system).SymbolicSupervisor(options)


def _to_efa_state(state: Any) -> Any:
    state = unwrap(state)
    if isinstance(state, EfaConfiguration):
        return state.ToEfaState()
    return state


def _supervisor_event(supervisor: Any, event: Any, controllable_only: bool = False) -> Any:
    raw = unwrap(event)
    if isinstance(raw, str):
        pool = supervisor.ControllableEvents if controllable_only else supervisor.System.Events
        for candidate in pool:
            if str(candidate) == raw:
                return candidate
        raise ValueError(f"Unknown event '{raw}'")
    return raw


def get_guard(supervisor: Any, event: Any) -> Any:
    """Supervisor ``EfaGuard`` object for a controllable ``event`` [MAL08].

    Wraps ``EfaSymbolicSupervisor.GetGuard``. Inspect it with
    :func:`guard_expression`, :func:`guard_holds`, :func:`allowed_states`,
    :func:`forbidden_states`, :func:`allowed_state_count`, and
    :func:`forbidden_state_count`.
    """

    supervisor = unwrap(supervisor)
    return supervisor.GetGuard(_supervisor_event(supervisor, event, controllable_only=True))


def guard(supervisor: Any, event: Any) -> str:
    """Readable supervisor guard of a controllable ``event`` (e.g. ``"count <= 1"``)."""

    return str(get_guard(supervisor, event).Expression)


def guard_objects(supervisor: Any) -> Dict[str, Any]:
    """``{event name: EfaGuard}`` for every controllable event of a symbolic supervisor [MAL08]."""

    result: Dict[str, Any] = {}
    for pair in unwrap(supervisor).Guards():
        result[str(pair.Key)] = pair.Value
    return result


def guards(supervisor: Any) -> Dict[str, str]:
    """``{event name: guard}`` for every controllable event of a symbolic supervisor."""

    result = {}
    for pair in unwrap(supervisor).Guards():
        result[str(pair.Key)] = str(pair.Value.Expression)
    return result


def guard_expression(efa_guard: Any) -> Expr:
    """Readable guard expression of an ``EfaGuard`` as an :class:`Expr` [MAL08]."""

    return Expr(unwrap(efa_guard).Expression)


def guard_holds(efa_guard: Any, state: Any) -> bool:
    """Whether the exact BDD guard ``G_e = N and pre_e(N)`` holds in ``state`` [MAL08].

    Accepts an ``EfaState`` or an ``EfaConfiguration``.
    """

    return bool(unwrap(efa_guard).Holds(_to_efa_state(state)))


def allowed_states(efa_guard: Any, max_count: int = 10_000) -> List[Any]:
    """Reachable controlled ``EfaState`` values where the plant enables the event and the guard allows it [MAL08]."""

    return list(unwrap(efa_guard).AllowedStates(Int32(max_count)))


def forbidden_states(efa_guard: Any, max_count: int = 10_000) -> List[Any]:
    """Reachable controlled ``EfaState`` values where the plant enables the event but the guard disables it [MAL08]."""

    return list(unwrap(efa_guard).ForbiddenStates(Int32(max_count)))


def allowed_state_count(efa_guard: Any) -> int:
    """Number of reachable controlled care-set states allowed by ``efa_guard``."""

    return big_integer(unwrap(efa_guard).AllowedStateCount)


def forbidden_state_count(efa_guard: Any) -> int:
    """Number of reachable controlled care-set states disabled by ``efa_guard``."""

    return big_integer(unwrap(efa_guard).ForbiddenStateCount)


def guard_is_always_true(efa_guard: Any) -> bool:
    """Whether ``efa_guard`` never disables its event in the controlled system."""

    return bool(unwrap(efa_guard).IsAlwaysTrue)


def guard_is_always_false(efa_guard: Any) -> bool:
    """Whether ``efa_guard`` always disables its event in the controlled system."""

    return bool(unwrap(efa_guard).IsAlwaysFalse)


def controllable_events(supervisor: Any) -> List[Any]:
    """Controllable events carrying supervisor guards (``EfaSymbolicSupervisor.ControllableEvents``)."""

    return to_list(unwrap(supervisor).ControllableEvents)


def initial_state(supervisor: Any) -> Any:
    """Initial global ``EfaState`` of a symbolic EFA supervisor."""

    return unwrap(supervisor).InitialState


def is_allowed(supervisor: Any, state: Any) -> bool:
    """Whether ``state`` satisfies the controlled-behaviour predicate ``N`` [OKMA11].

    Accepts an ``EfaState`` or an ``EfaConfiguration``.
    """

    return bool(unwrap(supervisor).IsAllowed(_to_efa_state(state)))


def is_reachable(supervisor: Any, state: Any) -> bool:
    """Whether ``state`` is reachable in the controlled system [OKMA11].

    Accepts an ``EfaState`` or an ``EfaConfiguration``.
    """

    return bool(unwrap(supervisor).IsReachable(_to_efa_state(state)))


def is_enabled(supervisor: Any, state: Any, event: Any) -> bool:
    """Whether ``event`` is enabled at ``state`` in the controlled system [OKMA11].

    Accepts an ``EfaState`` or an ``EfaConfiguration`` and an event object,
    facade or name.
    """

    supervisor = unwrap(supervisor)
    return bool(supervisor.IsEnabled(_to_efa_state(state), _supervisor_event(supervisor, event)))


def synthesis_statistics(supervisor: Any) -> Dict[str, Any]:
    """Detailed symbolic BDD synthesis statistics (``EfaSymbolicSupervisor.Statistics``) [THR24]."""

    from ultrades.symbolic import statistics as _sym_statistics

    return _sym_statistics(unwrap(supervisor))


def cif_supervisor(supervisor: Any) -> Any:
    """Underlying ``CifSymbolicSupervisor`` of an ``EfaSymbolicSupervisor`` (see :mod:`ultrades.cif`)."""

    return unwrap(supervisor).CifSupervisor


def supervisor_statistics(supervisor: Any) -> Dict[str, Any]:
    """``reachable_states``, ``controlled_states`` and ``is_empty`` of a symbolic EFA supervisor."""

    supervisor = unwrap(supervisor)
    return {
        "reachable_states": big_integer(supervisor.ReachableStates),
        "controlled_states": big_integer(supervisor.ControlledBehaviorStates),
        "is_empty": bool(supervisor.IsEmpty),
    }


def supervisor_to_automaton(supervisor: Any, max_states: int = 1_000_000):
    """Expand a symbolic EFA supervisor into an explicit DFA."""

    return unwrap(supervisor).ToDeterministicFiniteAutomaton(Int32(max_states))


def from_automata(plants: Iterable[Any], specifications: Iterable[Any]):
    """``EfaSystem.FromAutomata`` (3.1.0): one variable-free EFA per automaton."""

    return EfaSystem.FromAutomata(net_list(DeterministicFiniteAutomaton, plants, unwrap),
                                  net_list(DeterministicFiniteAutomaton, specifications, unwrap))


def to_cif(system: Any):
    """Export an ``EfaSystem`` as a ``CifModel`` (see :mod:`ultrades.cif`)."""

    return unwrap(system).ToCifModel()


def from_cif(model: Any):
    """Import a ``CifModel`` (for example from :func:`ultrades.cif.parse_cif`) as an ``EfaSystem``."""

    return EfaSystem.FromCifModel(unwrap(model))


def transition_system(model: Any, name: Optional[str] = None):
    """``EfaTransitionSystem`` (3.1.0): the configurations of an EFA or ``EfaSystem`` as a
    deterministic transition system (works with :mod:`ultrades.pipes` and
    :mod:`ultrades.systems`)."""

    model = unwrap(model)
    if isinstance(model, EfaSystem):
        return model.AsTransitionSystem(name)
    return model.AsTransitionSystem()


def configuration(automaton: Any, location: str, values: Optional[Dict[Any, int]] = None):
    """``EfaConfiguration`` of one EFA: a location plus variable values."""

    vals = net_dict(EfaVariable, Int32, values, key=unwrap, value=lambda v: Int32(int(v)))
    return EfaConfiguration(unwrap(automaton), str(location), vals)


def system_configuration(locations: Mapping[Any, str], values: Optional[Mapping[Any, int]] = None) -> Any:
    """``EfaConfiguration`` of one or more EFAs (3.1.0 multi-automaton constructor) [SAF07].

    ``locations`` maps each ``ExtendedFiniteAutomaton`` to its current location
    name; ``values`` optionally maps variables (:class:`Var` or ``EfaVariable``)
    to integer (or Boolean) values.
    """

    locs = net_dict(ExtendedFiniteAutomaton, String, locations, key=unwrap, value=str)
    vals = net_dict(EfaVariable, Int32, values, key=unwrap, value=lambda v: Int32(int(v)))
    return EfaConfiguration(locs, vals)


def efa_state(locations: Mapping[Any, str], values: Optional[Mapping[Any, int]] = None) -> Any:
    """Create a global ``EfaState`` covering automata locations and variable values [SAF07].

    Suitable for :func:`evaluate`, :func:`guard_holds`, :func:`is_allowed`,
    :func:`is_reachable` and :func:`is_enabled`.
    """

    locs = net_dict(ExtendedFiniteAutomaton, String, locations, key=unwrap, value=str)
    vals = net_dict(EfaVariable, Int32, {} if values is None else values, key=unwrap, value=lambda v: Int32(int(v)))
    return EfaState(locs, vals)


def to_efa_state(config: Any) -> Any:
    """Convert an ``EfaConfiguration`` into an ``EfaState`` (``EfaConfiguration.ToEfaState``, 3.1.0)."""

    return unwrap(config).ToEfaState()


def configuration_location(config: Any, automaton: Any = None) -> str:
    """Location name of a configuration (or of ``automaton`` in an ``EfaConfiguration`` / ``EfaState``)."""

    config = unwrap(config)
    if automaton is None:
        return str(config.Location)
    if isinstance(config, EfaState):
        return str(config.Location(unwrap(automaton)))
    return str(config.LocationOf(unwrap(automaton)))


def configuration_value(config: Any, var: Union[str, Any]) -> int:
    """Integer value of ``var`` (variable or name) in an ``EfaConfiguration`` or ``EfaState``."""

    config = unwrap(config)
    key = unwrap(var)
    if isinstance(config, EfaState) and isinstance(key, str):
        for candidate in config.Variables:
            if str(candidate.Name) == key:
                return int(config[candidate])
        raise KeyError(f"Unknown variable '{key}'")
    return int(config[key])


def configuration_values(config: Any) -> Dict[str, Any]:
    """``{"locations": {automaton: location}, "values": {variable: value}}`` of a configuration."""

    config = unwrap(config)
    return {
        "locations": {str(p.Key.Name): str(p.Value) for p in config.Locations},
        "values": {str(p.Key.Name): int(p.Value) for p in config.Values},
    }


def state_values(state: Any) -> Dict[str, Any]:
    """``{"locations": {automaton: location}, "values": {variable: value}}`` of an ``EfaState`` or ``EfaConfiguration``."""

    state = unwrap(state)
    if isinstance(state, EfaConfiguration):
        return configuration_values(state)
    return {
        "locations": {str(a.Name): str(state.Location(a)) for a in state.Automata},
        "values": {str(v.Name): int(state[v]) for v in state.Variables},
    }


def evaluate(expression: Any, state: Any) -> Union[int, bool]:
    """Evaluate an expression in an ``EfaState`` or ``EfaConfiguration`` (for example from a guard's forbidden states)."""

    expression = _expr(expression)
    state = _to_efa_state(state)
    if expression.IsBoolean:
        return bool(expression.EvaluateBoolean(state))
    return int(expression.Evaluate(state))


def discrete_clock(name: str, maximum: int):
    """``DiscreteClock``: a tick counter variable saturating at ``maximum`` [BW94].

    Use :func:`clock_reset` / :func:`clock_advance` (or ``clock.Reset()`` /
    ``clock.Advance()``) as updates, :func:`clock_at_least` /
    :func:`clock_at_most` as guards, and :func:`add_tick_self_loops` to let
    time pass in selected locations.
    """

    return DiscreteClock(str(name), Int32(maximum))


def clock_variable(clock: Any) -> Var:
    """Underlying bounded integer variable of a ``DiscreteClock``, as a :class:`Var` [BW94]."""

    return Var(unwrap(clock).Variable)


def clock_reset(clock: Any) -> Any:
    """Update ``c := 0`` that resets a ``DiscreteClock`` (``DiscreteClock.Reset``) [BW94]."""

    return unwrap(clock).Reset()


def clock_advance(clock: Any, saturating: bool = False) -> Any:
    """Update advancing a ``DiscreteClock`` by one tick [BW94].

    Returns ``c := c + 1`` (``DiscreteClock.Advance``) by default, or
    ``c := min(c + 1, Max)`` (``DiscreteClock.AdvanceSaturating``) when
    ``saturating=True``.
    """

    clock = unwrap(clock)
    return clock.AdvanceSaturating() if saturating else clock.Advance()


def clock_at_least(clock: Any, ticks: int) -> Expr:
    """Predicate ``c >= ticks`` for a ``DiscreteClock`` (``DiscreteClock.AtLeast``) [BW94]."""

    return Expr(unwrap(clock).AtLeast(Int32(ticks)))


def clock_at_most(clock: Any, ticks: int) -> Expr:
    """Predicate ``c <= ticks`` for a ``DiscreteClock`` (``DiscreteClock.AtMost``) [BW94]."""

    return Expr(unwrap(clock).AtMost(Int32(ticks)))


def add_tick_self_loops(clock: Any, automaton: Any, locations: Iterable[str], tick: Any = None,
                        saturating: bool = False):
    """Add ``tick`` self-loops that advance ``clock`` at ``locations``; returns the automaton.

    Without ``saturating`` a tick at the maximum value is disabled (the clock
    forces the next event); with it the clock just stays at its maximum.
    """

    clock = unwrap(clock)
    tick = unwrap(tick) if tick is not None else clock.DefaultTick
    names = net_array(String, locations, str)
    if saturating:
        return clock.AddSaturatingTickSelfLoops(unwrap(automaton), tick, names)
    return clock.AddTickSelfLoops(unwrap(automaton), tick, names)


# Rich notebook display: writing an EFA or EFA system in a cell draws it (see ultrades.notebook.display).
try:
    from ultrades.notebook.display import _auto_register as _nb_auto_register

    _nb_auto_register(ExtendedFiniteAutomaton, EfaSystem)
except Exception:  # pragma: no cover - display must never break the import
    pass
