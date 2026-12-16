"""NuGet assembly download and per-user cache management.

The UltraDES managed assemblies are not bundled into the wheel. On first use
they are downloaded from nuget.org into a per-user cache. The default package
version is pinned to :data:`DEFAULT_ULTRADES_VERSION` so the Python wrappers
always run against the C# API they were written for. Set
``ULTRADES_NUGET_VERSION`` to another version (or to ``latest`` for the newest
stable release) to override it.

Since UltraDES 3.1.0 the NuGet packages ship two builds, ``lib/net8.0`` and
``lib/netstandard2.1``. :func:`assembly_tfm` picks ``net8.0`` on CoreCLR 8 or
later and ``netstandard2.1`` on Mono and older runtimes (UltraDES 3.1.0 does
not support .NET Framework, which cannot load netstandard2.1 assemblies).
Older packages that only ship ``netstandard2.0`` are still handled.

UltraDES 3.1.0 also has a companion package, ``UltraDES.MaxPlus``, downloaded
by :func:`ensure_maxplus_assembly` into the same folder as ``UltraDES.dll``
when :mod:`ultrades.maxplus` is first imported.

UltraDES references assemblies that are not part of every .NET runtime
(``System.Formats.Nrbf`` 10.0 for reading legacy ``BinaryFormatter`` files,
and its ``System.Reflection.Metadata``/``System.Collections.Immutable`` 10.0
dependencies, plus ``Newtonsoft.Json``, ``Microsoft.Bcl.HashCode`` and
``Microsoft.Bcl.AsyncInterfaces``). :func:`ensure_dependencies` downloads the
matching runtime-specific builds into the same cache so :mod:`ultrades` can
resolve them on demand.
"""
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

_FLAT = "https://api.nuget.org/v3-flatcontainer"

#: UltraDES NuGet version used when ``ULTRADES_NUGET_VERSION`` is not set.
DEFAULT_ULTRADES_VERSION = "3.1.0"

#: Managed dependencies of UltraDES 3.x that the .NET runtime may not provide.
#: Each entry is ``(package id, version, assembly file name, target frameworks
#: in order of preference)``. ``{tfm}`` is replaced by the runtime-specific
#: framework (``net8.0``, ``net9.0``, ...) chosen by :func:`runtime_tfm`.
DEPENDENCIES = (
    ("System.Formats.Nrbf", "10.0.15", "System.Formats.Nrbf.dll", ("{tfm}", "netstandard2.0")),
    ("System.Reflection.Metadata", "10.0.15", "System.Reflection.Metadata.dll", ("{tfm}", "netstandard2.0")),
    ("System.Collections.Immutable", "10.0.15", "System.Collections.Immutable.dll", ("{tfm}", "netstandard2.0")),
    ("Microsoft.Bcl.HashCode", "6.0.0", "Microsoft.Bcl.HashCode.dll", ("netstandard2.1", "netstandard2.0")),
    ("Newtonsoft.Json", "13.0.3", "Newtonsoft.Json.dll", ("netstandard2.0",)),
    ("Microsoft.Bcl.AsyncInterfaces", "8.0.0", "Microsoft.Bcl.AsyncInterfaces.dll", ("netstandard2.1", "netstandard2.0")),
)

#: NuGet id of the Max-Plus companion package (new in UltraDES 3.1.0).
MAXPLUS_PACKAGE = "UltraDES.MaxPlus"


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


def _resolve_version(package):
    requested = requested_version()
    if requested:
        return requested
    versions = json.loads(_fetch(f"{_FLAT}/{package.lower()}/index.json", 30)).get("versions", [])
    version = sorted((v for v in versions if "-" not in v), key=_version_key)[-1] if versions else None
    if not version:
        raise RuntimeError(f"No stable NuGet versions found for {package!r}")
    return version


def assembly_tfm(kind, major):
    """Return the preferred ``lib/`` folder of the UltraDES packages.

    ``net8.0`` on CoreCLR 8 or later (.NET 8, 9, 10, ...) and ``netstandard2.1``
    everywhere else (Mono 6.4+, older CoreCLR, .NET Framework). .NET Framework
    cannot load netstandard2.1 assemblies, so UltraDES 3.1.0 does not support
    it; the netstandard2.1 build is still selected there so that the error
    comes from the runtime.
    """

    if str(kind).lower() == "coreclr" and int(major) >= 8:
        return "net8.0"
    return "netstandard2.1"


def tfm_preference(tfm):
    """Ordered ``lib/`` folders to try for the preferred framework ``tfm``."""

    if tfm == "net8.0":
        return ("net8.0", "netstandard2.1", "netstandard2.0")
    if tfm == "netstandard2.1":
        return ("netstandard2.1", "netstandard2.0")
    return (tfm, "netstandard2.1", "netstandard2.0")


def select_library(names, file_name, tfm=None):
    """Pick the archive member ``lib/<framework>/<file_name>`` that best matches ``tfm``.

    ``names`` are the entries of a NuGet package. Returns ``None`` when the
    package has no usable assembly. Without ``tfm`` the first match in
    alphabetical order of the framework folder is returned.
    """

    members = {}
    for name in names:
        parts = name.replace("\\", "/").split("/")
        if len(parts) == 3 and parts[0].lower() == "lib" and parts[2].lower() == file_name.lower():
            members[parts[1].lower()] = name
    if not members:
        return None
    if tfm:
        for framework in tfm_preference(tfm):
            if framework in members:
                return members[framework]
        return None
    return members[sorted(members)[0]]


def _download_library(package, version, file_name, target, tfm):
    payload = _fetch(f"{_FLAT}/{package.lower()}/{version.lower()}/{package.lower()}.{version.lower()}.nupkg", 60)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        selected = select_library(archive.namelist(), file_name, tfm)
        if selected is None:
            raise RuntimeError(f"{file_name} for {tfm or 'any framework'} was not found in NuGet package {package} {version}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as out:
            temp = Path(out.name)
            with archive.open(selected) as source:
                shutil.copyfileobj(source, out)
    temp.replace(target)
    return target


def assembly_dir(version, tfm=None, package="UltraDES"):
    """Cache folder of the ``package`` assemblies for ``version`` and framework ``tfm``."""

    folder = _cache_root() / package.lower() / version.lower()
    return folder / tfm if tfm else folder


def ensure_assembly(tfm=None):
    """Download ``UltraDES.dll`` if missing and return its path.

    ``tfm`` is the preferred framework from :func:`assembly_tfm`. When it is
    given the assembly is cached per framework (``.../ultrades/<version>/<tfm>/``)
    so the net8.0 and netstandard2.1 builds never overwrite each other.
    ``ULTRADES_NUGET_PACKAGE`` overrides the package id.
    """

    package = os.environ.get("ULTRADES_NUGET_PACKAGE", "UltraDES")
    version = _resolve_version(package)
    target = assembly_dir(version, tfm, package) / "UltraDES.dll"
    if target.is_file() and target.stat().st_size:
        return target
    return _download_library(package, version, "UltraDES.dll", target, tfm)


def ensure_maxplus_assembly(ultrades_dll, tfm=None):
    """Download ``UltraDES.MaxPlus.dll`` next to ``ultrades_dll`` if missing.

    The Max-Plus package is released in lockstep with UltraDES (it first
    exists in 3.1.0), so its version follows ``ULTRADES_NUGET_VERSION``. Set
    ``ULTRADES_MAXPLUS_NUGET_VERSION`` to choose another version. Returns the
    path of the assembly.
    """

    target = Path(ultrades_dll).parent / "UltraDES.MaxPlus.dll"
    if target.is_file() and target.stat().st_size:
        return target
    version = os.environ.get("ULTRADES_MAXPLUS_NUGET_VERSION", "").strip() or _resolve_version(MAXPLUS_PACKAGE)
    return _download_library(MAXPLUS_PACKAGE, version, "UltraDES.MaxPlus.dll", target, tfm)


def runtime_tfm(kind, major):
    """Return the NuGet ``lib/`` folder of the dependency assemblies.

    ``kind`` is the pythonnet runtime kind (``"CoreCLR"``, ``"Mono"`` or
    ``".NET Framework"``) and ``major`` the ``System.Environment.Version.Major``
    of the running runtime. CoreCLR 8, 9 and 10+ map to ``net8.0``, ``net9.0``
    and ``net10.0``; every other runtime uses the ``netstandard2.0`` builds.
    The UltraDES assembly itself is chosen by :func:`assembly_tfm`.
    """

    if str(kind).lower() == "coreclr" and int(major) >= 8:
        return f"net{min(int(major), 10)}.0"
    return "netstandard2.0"


def dependencies_dir(tfm):
    """Directory of the cached dependency assemblies for the framework ``tfm``."""

    return _cache_root() / "dependencies" / tfm


def ensure_dependencies(tfm):
    """Download the UltraDES dependency assemblies for ``tfm`` if missing.

    Returns the directory that holds them. Files already in the cache are not
    downloaded again, so this only touches the network on first use.
    """

    folder = dependencies_dir(tfm)
    for package, version, file_name, frameworks in DEPENDENCIES:
        target = folder / file_name
        if target.is_file() and target.stat().st_size:
            continue
        payload = _fetch(f"{_FLAT}/{package.lower()}/{version}/{package.lower()}.{version}.nupkg", 60)
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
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
