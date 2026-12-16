"""UltraDES Python package initialization."""
from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Optional
import warnings
from ultrades._assembly import ensure_assembly

__version__ = "3.1.1"

_RUNTIME_ENV_VAR = "ULTRADES_RUNTIME"
_PACKAGE_DIR = Path(__file__).resolve().parent
_ULTRADES_DLL = _PACKAGE_DIR / "UltraDES.dll"
_DLL_DIRECTORY_HANDLE = None
_DEPENDENCY_DIR: Optional[Path] = None
_DEPENDENCY_CONTEXT = None
_DEPENDENCY_HANDLERS: list = []
_DEPENDENCY_CACHE: dict = {}
_DEPENDENCY_ERROR: Optional[Exception] = None
_ASSEMBLY_TFM: Optional[str] = None
_MAXPLUS_DLL: Optional[Path] = None


def _ensure_ultrades_dll() -> None:
    """Locate ``UltraDES.dll``: a copy in the package folder wins, else NuGet.

    The NuGet build is chosen for the running runtime (``net8.0`` on .NET 8+,
    ``netstandard2.1`` on Mono and older runtimes), see
    :func:`ultrades._assembly.assembly_tfm`.
    """

    global _ULTRADES_DLL, _ASSEMBLY_TFM
    if _ULTRADES_DLL.exists():
        return
    from ultrades._assembly import assembly_tfm

    try:
        kind, major = _runtime_kind_and_major()
        _ASSEMBLY_TFM = assembly_tfm(kind, major)
    except Exception:  # pragma: no cover - runtime not loaded yet
        _ASSEMBLY_TFM = None
    _ULTRADES_DLL = ensure_assembly(_ASSEMBLY_TFM)


def _add_package_dir_to_loader_path() -> None:
    """Make the packaged .NET assembly discoverable on Windows, macOS and Linux."""

    global _DLL_DIRECTORY_HANDLE
    package_dir = str(_PACKAGE_DIR)
    if package_dir not in sys.path:
        sys.path.append(package_dir)

    # Python 3.8+ on Windows no longer searches PATH for DLL dependencies.
    # Keeping this handle alive preserves the directory for the process.
    if os.name == "nt" and hasattr(os, "add_dll_directory"):
        _DLL_DIRECTORY_HANDLE = os.add_dll_directory(package_dir)


def _load_pythonnet_runtime() -> None:
    """Ensure the pythonnet runtime is loaded.

    ``ULTRADES_RUNTIME`` can force a pythonnet runtime (for example ``mono`` on
    older Unix installations).  Without an explicit preference we try CoreCLR
    first, then Mono, so notebooks on Windows, macOS and Linux get a useful
    fallback without pythonnet defaulting to Mono on Linux.
    """

    _add_package_dir_to_loader_path()
    last_error: Optional[Exception] = None

    try:
        from pythonnet import load  # type: ignore
    except ImportError as exc:  # pragma: no cover - pythonnet is a hard dependency
        raise ImportError("pythonnet is required to use the ultrades package") from exc

    runtime_preference: Optional[str] = os.environ.get(_RUNTIME_ENV_VAR)
    runtime_candidates = [runtime_preference] if runtime_preference else []
    runtime_candidates.extend(["coreclr", "mono"])

    for candidate in runtime_candidates:
        if not candidate:
            continue
        try:
            load(candidate)
            break
        except Exception as exc:  # pragma: no cover - depends on environment
            last_error = exc
            if "already" in str(exc).lower():
                try:
                    import clr  # type: ignore  # noqa: F401
                    return
                except Exception:
                    pass
    else:
        raise RuntimeError(
            "Unable to load a pythonnet runtime. Set ULTRADES_RUNTIME=coreclr or "
            f"ULTRADES_RUNTIME=mono to choose one explicitly. Last error: {last_error}"
        )

    import clr  # type: ignore  # noqa: F401


def _add_assembly_dir_to_loader_path() -> None:
    global _DLL_DIRECTORY_HANDLE
    assembly_dir = str(_ULTRADES_DLL.parent)
    if assembly_dir not in sys.path:
        sys.path.append(assembly_dir)
    if os.name == "nt" and hasattr(os, "add_dll_directory"):
        _DLL_DIRECTORY_HANDLE = os.add_dll_directory(assembly_dir)


def add_ultrades_reference() -> None:
    """Load the packaged UltraDES assembly with an absolute-path fallback."""

    _ensure_ultrades_dll()
    _add_assembly_dir_to_loader_path()
    import clr  # type: ignore

    try:
        clr.AddReference("UltraDES")
    except Exception:
        if not _ULTRADES_DLL.exists():
            raise FileNotFoundError(
                f"UltraDES assembly not found at {_ULTRADES_DLL}. Reinstall the package "
                "and check network access to NuGet."
            )
        clr.AddReference(str(_ULTRADES_DLL))
    _install_dependency_resolver()


def add_maxplus_reference() -> Path:
    """Load the ``UltraDES.MaxPlus`` assembly (new in UltraDES 3.1.0) and return its path.

    The assembly is downloaded from NuGet into the folder of ``UltraDES.dll``
    on first use (a copy placed in the package folder wins).
    :mod:`ultrades.maxplus` calls this on import.
    """

    global _MAXPLUS_DLL
    add_ultrades_reference()
    import clr  # type: ignore

    if _MAXPLUS_DLL is None:
        bundled = _PACKAGE_DIR / "UltraDES.MaxPlus.dll"
        if bundled.exists():
            _MAXPLUS_DLL = bundled
        else:
            from ultrades._assembly import ensure_maxplus_assembly

            _MAXPLUS_DLL = ensure_maxplus_assembly(_ULTRADES_DLL, _ASSEMBLY_TFM)
    clr.AddReference(str(_MAXPLUS_DLL))
    return Path(_MAXPLUS_DLL)


def _runtime_kind_and_major():
    import System  # type: ignore
    from pythonnet import get_runtime_info  # type: ignore

    info = get_runtime_info()
    kind = info.kind if info is not None else "CoreCLR"
    return kind, System.Environment.Version.Major


def _install_dependency_resolver() -> None:
    """Make the UltraDES 3.x dependency assemblies resolvable.

    UltraDES 3.x references ``System.Formats.Nrbf`` 10.0 (legacy binary
    reader), ``System.Reflection.Metadata``/``System.Collections.Immutable``
    10.0 and ``Newtonsoft.Json``. .NET 8 and 9 already load older versions of
    some of them into the default load context, so the 10.0 builds cannot be
    loaded side by side there. On CoreCLR they are loaded into a dedicated
    ``AssemblyLoadContext`` and handed to the runtime through the ``Resolving``
    events; on Mono/.NET Framework an ``AppDomain.AssemblyResolve`` handler loads
    them from the cache. Assemblies are only loaded when UltraDES first needs
    them (for example when a legacy ``.bin`` file is read).

    A download failure (for example when offline) is not fatal: every feature
    that does not need these assemblies keeps working, and the original error
    is stored in :func:`runtime_info` and repeated as a warning.
    """

    global _DEPENDENCY_DIR, _DEPENDENCY_CONTEXT, _DEPENDENCY_ERROR
    if _DEPENDENCY_HANDLERS:
        return
    from ultrades._assembly import ensure_dependencies, runtime_tfm

    kind, major = _runtime_kind_and_major()
    try:
        _DEPENDENCY_DIR = ensure_dependencies(runtime_tfm(kind, major))
    except Exception as exc:  # pragma: no cover - depends on network access
        _DEPENDENCY_ERROR = exc
        warnings.warn(
            "Could not download the UltraDES dependency assemblies "
            f"({exc}). Reading legacy binary files and JSON features may fail.",
            RuntimeWarning,
            stacklevel=3,
        )
        return

    import System  # type: ignore
    from System.Reflection import Assembly, AssemblyName  # type: ignore

    def _candidate(simple_name):
        path = _DEPENDENCY_DIR / f"{simple_name}.dll"
        return path if path.is_file() else None

    if str(kind).lower() == "coreclr":
        from System import Func  # type: ignore
        from System.Runtime.Loader import AssemblyLoadContext  # type: ignore

        _DEPENDENCY_CONTEXT = AssemblyLoadContext("UltraDES.Dependencies", False)

        def _resolve(context, name):
            path = _candidate(name.Name)
            if path is None:
                return None
            assembly = _DEPENDENCY_CACHE.get(name.Name)
            if assembly is None:
                assembly = _DEPENDENCY_CONTEXT.LoadFromAssemblyPath(str(path))
                _DEPENDENCY_CACHE[name.Name] = assembly
            return assembly

        handler = Func[AssemblyLoadContext, AssemblyName, Assembly](_resolve)
        AssemblyLoadContext.Default.Resolving += handler
        _DEPENDENCY_CONTEXT.Resolving += handler
    else:  # pragma: no cover - Mono / .NET Framework fallback
        from System import ResolveEventHandler  # type: ignore

        def _resolve(sender, args):
            path = _candidate(AssemblyName(args.Name).Name)
            if path is None:
                return None
            simple = path.stem
            if simple not in _DEPENDENCY_CACHE:
                _DEPENDENCY_CACHE[simple] = Assembly.LoadFrom(str(path))
            return _DEPENDENCY_CACHE[simple]

        handler = ResolveEventHandler(_resolve)
        System.AppDomain.CurrentDomain.AssemblyResolve += handler
    # Keep the delegate alive for the lifetime of the process.
    _DEPENDENCY_HANDLERS.append(handler)


def runtime_info() -> dict:
    """Describe the loaded UltraDES assembly and its runtime environment.

    Returns a dictionary with the wrapper version, the UltraDES assembly path
    and version, the .NET runtime description, the dependency cache directory
    and any dependency download error. Useful when reporting issues.
    """

    add_ultrades_reference()
    import System  # type: ignore
    from System.Runtime.InteropServices import RuntimeInformation  # type: ignore
    from UltraDES import DeterministicFiniteAutomaton  # type: ignore  # noqa: F401

    assembly = next(
        (a for a in System.AppDomain.CurrentDomain.GetAssemblies() if a.GetName().Name == "UltraDES"),
        None,
    )
    return {
        "ultrades_python": __version__,
        "ultrades_assembly": str(assembly.Location) if assembly is not None else str(_ULTRADES_DLL),
        "ultrades_version": str(assembly.GetName().Version) if assembly is not None else None,
        "ultrades_framework": _ASSEMBLY_TFM,
        "maxplus_assembly": str(_MAXPLUS_DLL) if _MAXPLUS_DLL else None,
        "runtime": str(RuntimeInformation.FrameworkDescription),
        "dependencies_dir": str(_DEPENDENCY_DIR) if _DEPENDENCY_DIR else None,
        "dependency_error": repr(_DEPENDENCY_ERROR) if _DEPENDENCY_ERROR else None,
    }


_load_pythonnet_runtime()

__all__ = [
    "add_maxplus_reference",
    "add_ultrades_reference",
    "automata",
    "bisimulation",
    "cif",
    "conversions",
    "detectability",
    "efa",
    "maxplus",
    "opacity",
    "petrinets",
    "pipes",
    "runtime_info",
    "symbolic",
    "systems",
    "timed",
]
