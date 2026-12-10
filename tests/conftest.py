"""Test configuration.

Set ``ULTRADES_TEST_DOTNET`` to a .NET major version (for example ``8``) to run
the suite on that runtime. Without it pythonnet picks the newest installed
runtime, so CI legs for different .NET versions would all run on the newest.
"""
import json
import os
import tempfile

_major = os.environ.get("ULTRADES_TEST_DOTNET", "").strip()
if _major:
    import pythonnet

    _config = {
        "runtimeOptions": {
            "tfm": f"net{_major}.0",
            "framework": {"name": "Microsoft.NETCore.App", "version": f"{_major}.0.0"},
            "rollForward": "LatestPatch",
        }
    }
    _path = os.path.join(tempfile.mkdtemp(prefix="ultrades-tests-"), "runtimeconfig.json")
    with open(_path, "w", encoding="utf-8") as handle:
        json.dump(_config, handle)
    pythonnet.load("coreclr", runtime_config=_path)
else:
    # Load the runtime pythonnet picks by default (as the library does).
    import ultrades  # noqa: F401


def pytest_report_header(config):
    try:
        import System

        version = str(System.Environment.Version)
    except ImportError:  # pythonnet runtime not loaded by this hook
        version = "unknown"
    return f".NET runtime: {version}"
