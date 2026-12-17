"""Friendly errors for the optional ``notebook`` extra."""
from __future__ import annotations

import importlib
from typing import Any

_PIP = {"ipywidgets": "ipywidgets", "matplotlib": "matplotlib", "graphviz": "graphviz"}


class MissingDependencyError(ImportError):
    """An optional dependency of :mod:`ultrades.notebook` is not installed."""


def require(module: str, feature: str) -> Any:
    """Import ``module`` or raise :class:`MissingDependencyError` naming the extra."""

    try:
        return importlib.import_module(module)
    except ImportError as exc:
        package = _PIP.get(module.split(".")[0], module.split(".")[0])
        raise MissingDependencyError(
            f"ultrades.notebook.{feature} needs the optional package '{package}'. "
            f"Install it with: pip install \"ultrades-python[notebook]\" (or pip install {package})."
        ) from exc
