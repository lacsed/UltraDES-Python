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
  Thuijsman, Hendriks and Reniers [THR24], with one readable guard per
  controllable event (:func:`guards`).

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

from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from ultrades._interop import Int32, net_array, net_dict, net_list, py_value, to_list, unwrap
from ultrades._common import big_integer

from System import Boolean, String  # noqa: E402
from UltraDES import AbstractEvent, DeterministicFiniteAutomaton  # noqa: E402
from UltraDES.Efa import (  # noqa: E402
    DiscreteClock,
    EfaConfiguration,
    EfaExpression,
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
    "Expr",
    "FALSE",
    "TRUE",
    "add_event_condition",
    "add_marking_condition",
    "add_plant",
    "add_specification",
    "add_state_invariant",
    "add_tick_self_loops",
    "add_transition",
    "add_variable",
    "and_",
    "assign",
    "at",
    "at_any",
    "boolean_variable",
    "configuration",
    "configuration_values",
    "constant",
    "decrement",
    "discrete_clock",
    "efa",
    "efa_system",
    "equivalent",
    "evaluate",
    "flatten",
    "flattened_supervisor",
    "from_automata",
    "from_cif",
    "guard",
    "guards",
    "if_then_else",
    "implies",
    "in_",
    "increment",
    "max_",
    "min_",
    "not_",
    "or_",
    "state_space_size",
    "supervisor_statistics",
    "supervisor_to_automaton",
    "symbolic_supervisor",
    "to_cif",
    "transition_system",
    "variable",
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
    def __mod__(self, other): return Expr(EfaExpression.Mod(self._expr, _expr(other)))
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
        return bool(self._expr.IsBoolean)

    def __bool__(self):
        raise TypeError("an EFA expression has no truth value; use & | ~ instead of and/or/not")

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


def in_(expression: Any, values: Iterable[int]) -> Expr:
    """Membership predicate ``expression in {values}``."""

    return Expr(expression).isin(values)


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


def guard(supervisor: Any, event: Any) -> str:
    """Readable supervisor guard of a controllable ``event`` (e.g. ``"count <= 1"``)."""

    return str(unwrap(supervisor).GetGuard(unwrap(event)).Expression)


def guards(supervisor: Any) -> Dict[str, str]:
    """``{event name: guard}`` for every controllable event of a symbolic supervisor."""

    result = {}
    for pair in unwrap(supervisor).Guards():
        result[str(pair.Key)] = str(pair.Value.Expression)
    return result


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


def configuration_values(config: Any) -> Dict[str, Any]:
    """``{"locations": {automaton: location}, "values": {variable: value}}`` of a configuration."""

    config = unwrap(config)
    return {
        "locations": {str(p.Key.Name): str(p.Value) for p in config.Locations},
        "values": {str(p.Key.Name): int(p.Value) for p in config.Values},
    }


def evaluate(expression: Any, state: Any) -> Union[int, bool]:
    """Evaluate an expression in an ``EfaState`` (for example from a guard's forbidden states)."""

    expression = _expr(expression)
    state = unwrap(state)
    if expression.IsBoolean:
        return bool(expression.EvaluateBoolean(state))
    return int(expression.Evaluate(state))


def discrete_clock(name: str, maximum: int):
    """``DiscreteClock``: a tick counter variable saturating at ``maximum`` [BW94].

    Use ``clock.Reset()`` / ``clock.Advance()`` as updates and
    ``Expr(clock.AtLeast(n))`` / ``Expr(clock.AtMost(n))`` as guards, and
    :func:`add_tick_self_loops` to let time pass in some locations.
    """

    return DiscreteClock(str(name), Int32(maximum))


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
