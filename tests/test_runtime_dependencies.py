"""UltraDES 3.1.0 pin, framework selection and dependency assembly resolution."""
from pathlib import Path

import ultrades
from ultrades import _assembly


def test_default_version_is_pinned_to_3_1_0(monkeypatch):
    monkeypatch.delenv("ULTRADES_NUGET_VERSION", raising=False)
    assert _assembly.DEFAULT_ULTRADES_VERSION == "3.1.0"
    assert _assembly.requested_version() == "3.1.0"
    monkeypatch.setenv("ULTRADES_NUGET_VERSION", "latest")
    assert _assembly.requested_version() is None
    monkeypatch.setenv("ULTRADES_NUGET_VERSION", "2.2.5.3")
    assert _assembly.requested_version() == "2.2.5.3"


def test_dependency_manifest_lists_dependencies():
    packages = {(p, v) for p, v, _, _ in _assembly.DEPENDENCIES}
    assert ("System.Formats.Nrbf", "10.0.15") in packages
    assert ("Microsoft.Bcl.HashCode", "6.0.0") in packages
    assert ("Microsoft.Bcl.AsyncInterfaces", "8.0.0") in packages
    assert _assembly.MAXPLUS_PACKAGE == "UltraDES.MaxPlus"


def test_runtime_tfm_mapping():
    assert _assembly.runtime_tfm("CoreCLR", 8) == "net8.0"
    assert _assembly.runtime_tfm("CoreCLR", 9) == "net9.0"
    assert _assembly.runtime_tfm("CoreCLR", 11) == "net10.0"
    assert _assembly.runtime_tfm("Mono", 4) == "netstandard2.0"


def test_runtime_info_reports_3_1_0_and_dependencies():
    info = ultrades.runtime_info()
    assert info["ultrades_python"] == ultrades.__version__ == "3.1.0"
    assert info["ultrades_version"].startswith("3.1.0")
    assert info["ultrades_framework"] in ("net8.0", "netstandard2.1")
    assert info["dependency_error"] is None
    folder = Path(info["dependencies_dir"])
    for name in ("System.Formats.Nrbf.dll", "Microsoft.Bcl.HashCode.dll", "System.Reflection.Metadata.dll"):
        assert (folder / name).is_file()


def test_nrbf_10_resolves_on_demand():
    ultrades.add_ultrades_reference()
    from System.Reflection import AssemblyName
    from System.Runtime.Loader import AssemblyLoadContext

    assembly = AssemblyLoadContext.Default.LoadFromAssemblyName(AssemblyName("System.Formats.Nrbf, Version=10.0.0.0"))
    assert assembly.GetName().Version.Major == 10


def test_assembly_framework_selection():
    assert _assembly.assembly_tfm("CoreCLR", 8) == "net8.0"
    assert _assembly.assembly_tfm("CoreCLR", 10) == "net8.0"
    assert _assembly.assembly_tfm("CoreCLR", 6) == "netstandard2.1"
    assert _assembly.assembly_tfm("Mono", 6) == "netstandard2.1"
    assert _assembly.assembly_tfm("NetFx", 4) == "netstandard2.1"
    names = ["lib/net8.0/UltraDES.dll", "lib/netstandard2.1/UltraDES.dll", "lib/net8.0/UltraDES.xml"]
    assert _assembly.select_library(names, "UltraDES.dll", "net8.0") == "lib/net8.0/UltraDES.dll"
    assert _assembly.select_library(names, "UltraDES.dll", "netstandard2.1") == "lib/netstandard2.1/UltraDES.dll"
    assert _assembly.select_library(["lib/netstandard2.1/UltraDES.dll"], "UltraDES.dll", "net8.0") == "lib/netstandard2.1/UltraDES.dll"
    assert _assembly.select_library(["README.md"], "UltraDES.dll", "net8.0") is None


def test_assembly_cache_is_per_framework():
    a = _assembly.assembly_dir("3.1.0", "net8.0")
    b = _assembly.assembly_dir("3.1.0", "netstandard2.1")
    assert a != b and a.parent == b.parent


def test_maxplus_reference_loads_next_to_ultrades():
    path = ultrades.add_maxplus_reference()
    assert Path(str(path)).name == "UltraDES.MaxPlus.dll"
    assert ultrades.runtime_info()["maxplus_assembly"]
