"""NuGet assembly download and per-user cache management.

The UltraDES managed assembly is not bundled into the wheel. On first use it is
downloaded from nuget.org into a per-user cache. Since UltraDES-Python 3.0.0 the
default package version is pinned to :data:`DEFAULT_ULTRADES_VERSION` so the
Python wrappers always run against the C# API they were written for. Set
``ULTRADES_NUGET_VERSION`` to another version (or to ``latest`` for the newest
stable release, the pre-3.0.0 behavior) to override it.

UltraDES 3.0.0 also references assemblies that are not part of every .NET
runtime (``System.Formats.Nrbf`` 10.0 for reading legacy ``BinaryFormatter``
files, and its ``System.Reflection.Metadata``/``System.Collections.Immutable``
10.0 dependencies, plus ``Newtonsoft.Json`` and ``Microsoft.Bcl.HashCode``).
:func:`ensure_dependencies` downloads the matching runtime-specific builds into
the same cache so :mod:`ultrades` can resolve them on demand.
"""
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import urllib.request
import zipfile

_FLAT = "https://api.nuget.org/v3-flatcontainer"

#: UltraDES NuGet version used when ``ULTRADES_NUGET_VERSION`` is not set.
DEFAULT_ULTRADES_VERSION = "3.0.0"

#: Managed dependencies of UltraDES 3.0.0 that the .NET runtime may not provide.
#: Each entry is ``(package id, version, assembly file name, target frameworks
#: in order of preference)``. ``{tfm}`` is replaced by the runtime-specific
#: framework (``net8.0``, ``net9.0``, ...) chosen by :func:`runtime_tfm`.
DEPENDENCIES = (
    ("System.Formats.Nrbf", "10.0.15", "System.Formats.Nrbf.dll", ("{tfm}", "netstandard2.0")),
    ("System.Reflection.Metadata", "10.0.15", "System.Reflection.Metadata.dll", ("{tfm}", "netstandard2.0")),
    ("System.Collections.Immutable", "10.0.15", "System.Collections.Immutable.dll", ("{tfm}", "netstandard2.0")),
    ("Microsoft.Bcl.HashCode", "6.0.0", "Microsoft.Bcl.HashCode.dll", ("netstandard2.1", "netstandard2.0")),
    ("Newtonsoft.Json", "13.0.3", "Newtonsoft.Json.dll", ("netstandard2.0",)),
)


def _version_key(version):
    release, _, pre = version.split("+", 1)[0].partition("-")
    return (tuple(int(p) if p.isdigit() else p.lower() for p in release.split(".")), not bool(pre))


def _cache_root():
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "UltraDES" / "assemblies"
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ultrades" / "assemblies"


def _fetch(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "UltraDES-Python"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def requested_version():
    """Return the UltraDES NuGet version to use, or ``None`` for "latest stable"."""

    requested = os.environ.get("ULTRADES_NUGET_VERSION", DEFAULT_ULTRADES_VERSION).strip()
    return None if requested.lower() in ("", "latest") else requested


def ensure_assembly():
    package = os.environ.get("ULTRADES_NUGET_PACKAGE", "UltraDES")
    requested = requested_version()
    if requested:
        version = requested
    else:
        versions = json.loads(_fetch(f"{_FLAT}/{package.lower()}/index.json", 30)).get("versions", [])
        version = sorted((v for v in versions if "-" not in v), key=_version_key)[-1] if versions else None
    if not version:
        raise RuntimeError(f"No stable NuGet versions found for {package!r}")
    target = _cache_root() / package.lower() / version.lower() / "UltraDES.dll"
    if target.is_file() and target.stat().st_size:
        return target
    payload = _fetch(f"{_FLAT}/{package.lower()}/{version.lower()}/{package.lower()}.{version.lower()}.nupkg", 60)
    with zipfile.ZipFile(__import__("io").BytesIO(payload)) as archive:
        members = [n for n in archive.namelist() if n.replace("\\", "/").lower().endswith("/ultrades.dll")]
        if not members:
            raise RuntimeError(f"UltraDES.dll was not found in NuGet package {package} {version}")
        selected = min(members, key=lambda n: ("netstandard2.0" not in n.lower(), n.lower()))
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
            temp = Path(out.name)
            with archive.open(selected) as source:
                shutil.copyfileobj(source, out)
    temp.replace(target)
    return target


def runtime_tfm(kind, major):
    """Return the NuGet ``lib/`` folder that matches the running .NET runtime.

    ``kind`` is the pythonnet runtime kind (``"CoreCLR"``, ``"Mono"`` or
    ``".NET Framework"``) and ``major`` the ``System.Environment.Version.Major``
    of the running runtime. CoreCLR 8, 9 and 10+ map to ``net8.0``, ``net9.0``
    and ``net10.0``; every other runtime uses the ``netstandard2.0`` builds.
    """

    if str(kind).lower() == "coreclr" and int(major) >= 8:
        return f"net{min(int(major), 10)}.0"
    return "netstandard2.0"


def dependencies_dir(tfm):
    """Directory of the cached dependency assemblies for the framework ``tfm``."""

    return _cache_root() / "dependencies" / tfm


def ensure_dependencies(tfm):
    """Download the UltraDES 3.0.0 dependency assemblies for ``tfm`` if missing.

    Returns the directory that holds them. Files already in the cache are not
    downloaded again, so this only touches the network on first use.
    """

    folder = dependencies_dir(tfm)
    for package, version, file_name, frameworks in DEPENDENCIES:
        target = folder / file_name
        if target.is_file() and target.stat().st_size:
            continue
        payload = _fetch(f"{_FLAT}/{package.lower()}/{version}/{package.lower()}.{version}.nupkg", 60)
        with zipfile.ZipFile(__import__("io").BytesIO(payload)) as archive:
            names = {n.replace("\\", "/").lower(): n for n in archive.namelist()}
            member = None
            for framework in frameworks:
                member = names.get(f"lib/{framework.format(tfm=tfm)}/{file_name}".lower())
                if member:
                    break
            if member is None:
                raise RuntimeError(f"{file_name} was not found in NuGet package {package} {version}")
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
                temp = Path(out.name)
                with archive.open(member) as source:
                    shutil.copyfileobj(source, out)
        temp.replace(target)
    return folder
