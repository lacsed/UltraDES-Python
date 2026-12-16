"""Python/.NET conversion helpers shared by the UltraDES 3.1.0 wrapper modules.

These helpers turn Python values (lists, tuples, dictionaries, callables,
names) into the .NET collections and delegates that the UltraDES C# API
expects, and turn .NET results back into plain Python values. They are
internal: the public API lives in :mod:`ultrades.petrinets`,
:mod:`ultrades.pipes`, :mod:`ultrades.systems`, :mod:`ultrades.conversions`,
:mod:`ultrades.efa`, :mod:`ultrades.timed` and :mod:`ultrades.maxplus`.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable, Dict, Iterable, List as PyList, Optional

from ultrades import add_ultrades_reference

add_ultrades_reference()

from System import Array, Double, Func, Int32, String, Type, UInt32  # noqa: E402
from System.Collections.Generic import Dictionary, HashSet, List  # noqa: E402


def as_iterable(value: Any) -> PyList[Any]:
    """Return ``value`` as a list; a single non-iterable or string becomes ``[value]``."""

    if value is None:
        return []
    if isinstance(value, (str, bytes)) or not hasattr(value, "__iter__"):
        return [value]
    return list(value)


def net_list(item_type: Any, items: Optional[Iterable[Any]], convert: Optional[Callable[[Any], Any]] = None):
    """``List<item_type>`` built from ``items`` (optionally mapped through ``convert``)."""

    result = List[item_type]()
    for item in as_iterable(items):
        result.Add(convert(item) if convert else item)
    return result


def net_array(item_type: Any, items: Optional[Iterable[Any]], convert: Optional[Callable[[Any], Any]] = None):
    """``item_type[]`` built from ``items``."""

    values = [convert(item) if convert else item for item in as_iterable(items)]
    return Array[item_type](values)


def net_hashset(item_type: Any, items: Optional[Iterable[Any]], convert: Optional[Callable[[Any], Any]] = None):
    """``HashSet<item_type>`` built from ``items``."""

    result = HashSet[item_type]()
    for item in as_iterable(items):
        result.Add(convert(item) if convert else item)
    return result


def net_dict(key_type: Any, value_type: Any, mapping: Optional[Any], key=None, value=None):
    """``Dictionary<key_type, value_type>`` from a mapping or (key, value) pairs.

    ``key`` and ``value`` are optional converters applied to each entry.
    Returns ``None`` when ``mapping`` is ``None`` (the C# default).
    """

    if mapping is None:
        return None
    result = Dictionary[key_type, value_type]()
    items = mapping.items() if isinstance(mapping, Mapping) else mapping
    for k, v in items:
        result[key(k) if key else k] = value(v) if value else v
    return result


def uint(value: Any, argument: str = "value"):
    """Convert a nonnegative integer to ``System.UInt32``."""

    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{argument} must be a nonnegative integer") from exc
    if number < 0 or number > 0xFFFFFFFF:
        raise ValueError(f"{argument} must be a nonnegative UInt32 integer")
    return UInt32(number)


def func(argument_type: Any, result_type: Any, callable_or_mapping: Any, convert_result=None):
    """``Func<argument_type, result_type>`` from a Python callable or mapping.

    A mapping is looked up by key (the .NET object, then its string form).
    Returns ``None`` when ``callable_or_mapping`` is ``None``.
    """

    if callable_or_mapping is None:
        return None
    if isinstance(callable_or_mapping, Mapping):
        table = callable_or_mapping

        def lookup(item):
            if item in table:
                return table[item]
            return table[str(item)]

        target = lookup
    else:
        target = callable_or_mapping
    if convert_result is not None:
        inner = target

        def target(item):  # noqa: F811 - wraps the user callable
            return convert_result(inner(item))

    return Func[argument_type, result_type](target)


def double_matrix(rows: Iterable[Iterable[float]]):
    """``double[,]`` from a list of rows (all rows must have the same length)."""

    rows = [list(r) for r in rows]
    n = len(rows)
    m = len(rows[0]) if rows else 0
    if any(len(r) != m for r in rows):
        raise ValueError("all rows must have the same length")
    result = Array.CreateInstance(Double, n, m)
    for i, row in enumerate(rows):
        for j, entry in enumerate(row):
            result[i, j] = float(entry)
    return result


def matrix_to_lists(matrix: Any, convert: Callable[[Any], Any] = lambda x: x) -> PyList[PyList[Any]]:
    """Convert a .NET two-dimensional array (``T[,]``) into a list of rows."""

    if matrix is None:
        return []
    rows, cols = matrix.GetLength(0), matrix.GetLength(1)
    return [[convert(matrix[i, j]) for j in range(cols)] for i in range(rows)]


def to_dict(dictionary: Any, key=None, value=None) -> Dict[Any, Any]:
    """Convert a .NET dictionary (or ``KeyValuePair`` sequence) into a Python ``dict``."""

    if dictionary is None:
        return {}
    result = {}
    for pair in dictionary:
        k, v = pair.Key, pair.Value
        result[key(k) if key else k] = value(v) if value else v
    return result


def py_value(value: Any) -> Any:
    """Wrap UltraDES states and events in the Python facades of :mod:`ultrades.automata`.

    Other values are returned unchanged. The facades compare equal to the C#
    objects and print by name.
    """

    from UltraDES import AbstractEvent, AbstractState

    if isinstance(value, AbstractState):
        from ultrades.automata import PythonState

        return PythonState(value)
    if isinstance(value, AbstractEvent):
        from ultrades.automata import PythonEvent

        return PythonEvent(value)
    return value


def to_list(sequence: Any, convert: Optional[Callable[[Any], Any]] = None) -> PyList[Any]:
    """Convert a .NET sequence into a Python list (``None`` becomes ``[]``).

    Without ``convert``, UltraDES states and events are wrapped by :func:`py_value`.
    """

    if sequence is None:
        return []
    return [convert(item) if convert else py_value(item) for item in sequence]


def name_of(obj: Any) -> str:
    """Readable name of an UltraDES object (``Alias``, ``Name`` or ``str``)."""

    for attribute in ("Alias", "Name"):
        try:
            value = getattr(obj, attribute)
        except Exception:  # pragma: no cover - attribute missing
            continue
        if isinstance(value, str):
            return value
    return str(obj)


def generic_arguments(obj: Any, interface_prefix: str):
    """Generic type arguments of the first implemented interface whose name starts with ``interface_prefix`` (arity 2).

    Used to call the generic static helpers of ``UltraDES.Systems`` without
    spelling out ``TState`` and ``TLabel`` by hand.
    """

    clr_type = obj.GetType()
    candidates = [clr_type] + list(clr_type.GetInterfaces())
    for candidate in candidates:
        if candidate.IsGenericType and candidate.GetGenericTypeDefinition().Name.split("`")[0] == interface_prefix:
            return list(candidate.GetGenericArguments())
    raise TypeError(f"{clr_type.FullName} does not implement UltraDES.Systems.{interface_prefix}<TState, TLabel>")


def unwrap(value: Any) -> Any:
    """Return the C# object behind a Python facade (``PythonEvent``, ``PythonState``, ...)."""

    to_csharp = getattr(value, "_to_csharp", None)
    return to_csharp() if callable(to_csharp) else value


__all__ = [
    "Array",
    "Double",
    "Int32",
    "String",
    "Type",
    "UInt32",
    "as_iterable",
    "double_matrix",
    "func",
    "generic_arguments",
    "matrix_to_lists",
    "name_of",
    "net_array",
    "net_dict",
    "net_hashset",
    "net_list",
    "py_value",
    "to_dict",
    "to_list",
    "uint",
    "unwrap",
]
