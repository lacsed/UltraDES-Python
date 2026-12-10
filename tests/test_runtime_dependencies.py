"""UltraDES 3.0.0 pin and dependency assembly resolution."""
from pathlib import Path

import ultrades
from ultrades import _assembly


def test_default_version_is_pinned_to_3_0_0(monkeypatch):
    monkeypatch.delenv("ULTRADES_NUGET_VERSION", raising=False)
    assert _assembly.DEFAULT_ULTRADES_VERSION == "3.0.0"
    assert _assembly.requested_version() == "3.0.0"
    monkeypatch.setenv("ULTRADES_NUGET_VERSION", "latest")
    assert _assembly.requested_version() is None
    monkeypatch.setenv("ULTRADES_NUGET_VERSION", "2.2.5.3")
    assert _assembly.requested_version() == "2.2.5.3"


def test_dependency_manifest_lists_new_3_0_0_dependencies():
    packages = {(p, v) for p, v, _, _ in _assembly.DEPENDENCIES}
    assert ("System.Formats.Nrbf", "10.0.15") in packages
    assert ("Microsoft.Bcl.HashCode", "6.0.0") in packages


def test_runtime_tfm_mapping():
    assert _assembly.runtime_tfm("CoreCLR", 8) == "net8.0"
    assert _assembly.runtime_tfm("CoreCLR", 9) == "net9.0"
    assert _assembly.runtime_tfm("CoreCLR", 11) == "net10.0"
    assert _assembly.runtime_tfm("Mono", 4) == "netstandard2.0"


def test_runtime_info_reports_3_0_0_and_dependencies():
    info = ultrades.runtime_info()
    assert info["ultrades_python"] == ultrades.__version__ == "3.0.0"
    assert info["ultrades_version"].startswith("3.0.0")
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
