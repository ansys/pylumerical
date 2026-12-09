# Copyright (C) 2025 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Test loading ``lumapi`` from the Lumerical installation when importing PyLumerical.

These tests use fake installations and don't require Lumerical.
"""

import importlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import types

import pytest

import ansys.lumerical.core as lumcore
import ansys.lumerical.core.autodiscovery as autodiscovery

pytestmark = pytest.mark.usefixtures("isolated_lumapi_state")

_FAKE_LUMAPI_SOURCE = """
class InteropPaths:
    LUMERICALINSTALLDIR = ""

    @classmethod
    def setLumericalInstallPath(cls, lumerical_path):
        \"\"\"Set the installation path.\"\"\"
        cls.LUMERICALINSTALLDIR = lumerical_path


class FDTD:
    pass


marker = "fake-lumapi"
"""

_FULL_FAKE_LUMAPI_SOURCE = _FAKE_LUMAPI_SOURCE + "".join(
    f"\nclass {name}:\n    pass\n" for name in lumcore._LUMAPI_EXPORTS if name not in ("FDTD", "InteropPaths")
)
"""Fake ``lumapi`` source that defines every name in ``ansys.lumerical.core._LUMAPI_EXPORTS``."""

_SLOW_FAKE_LUMAPI_SOURCE = (
    """
import _lumapi_test_sync

_lumapi_test_sync.started.set()
_lumapi_test_sync.release.wait(10)
"""
    + _FAKE_LUMAPI_SOURCE
)
"""Fake ``lumapi`` source that pauses partway through until the test releases it."""

_THREAD_TIMEOUT = 10


def _make_install(tmp_path, lumapi_source=_FAKE_LUMAPI_SOURCE):
    """Create a fake Lumerical installation, shipping ``api/python/lumapi.py`` unless the source is ``None``."""
    install_dir = tmp_path / "v261"
    api_python_dir = install_dir / "api" / "python"
    api_python_dir.mkdir(parents=True)
    if lumapi_source is not None:
        (api_python_dir / "lumapi.py").write_text(lumapi_source, encoding="utf-8")
    return install_dir


def _lumapi_path(install_dir):
    return str(install_dir / "api" / "python" / "lumapi.py")


def _add_bundled_lumopt2(install_dir):
    """Add a bundled ``lumopt2`` package to a fake installation and return its directory."""
    lumopt2_dir = install_dir / "api" / "python" / "lumopt2"
    lumopt2_dir.mkdir()
    (lumopt2_dir / "__init__.py").write_text("x = 'bundled'\n", encoding="utf-8")
    return lumopt2_dir


class _ResultThread(threading.Thread):
    """Thread that keeps the return value or exception of its target."""

    def __init__(self, target):
        super().__init__(daemon=True)
        self._target_function = target
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self._target_function()
        except BaseException as exc:  # noqa: BLE001
            self.error = exc


class TestLoadLumapi:
    """Test ``_load_lumapi``."""

    def test_loads_file_as_top_level_lumapi(self, tmp_path):
        """Load the installed file and register it as the top-level ``lumapi`` module."""
        lumapi_path = _lumapi_path(_make_install(tmp_path))

        lumapi_module = lumcore._load_lumapi(lumapi_path)

        assert lumapi_module.__name__ == "lumapi"
        assert lumapi_module.marker == "fake-lumapi"
        assert Path(lumapi_module.__file__).resolve() == Path(lumapi_path).resolve()
        assert sys.modules["lumapi"] is lumapi_module

    def test_reuses_lumapi_already_loaded_from_same_file(self, tmp_path):
        """Reuse a ``lumapi`` module that was already loaded from the installed file."""
        lumapi_path = _lumapi_path(_make_install(tmp_path))
        first_module = lumcore._load_lumapi(lumapi_path)

        assert lumcore._load_lumapi(lumapi_path) is first_module

    def test_raises_when_different_lumapi_loaded(self, tmp_path):
        """Raise when a ``lumapi`` module from another location is already loaded."""
        lumapi_path = _lumapi_path(_make_install(tmp_path))
        conflicting_module = types.ModuleType("lumapi")
        conflicting_module.__file__ = str(tmp_path / "elsewhere" / "lumapi.py")
        sys.modules["lumapi"] = conflicting_module

        with pytest.raises(RuntimeError, match="A different 'lumapi' module is already loaded"):
            lumcore._load_lumapi(lumapi_path)

        assert sys.modules["lumapi"] is conflicting_module

    def test_raises_when_loaded_lumapi_has_no_file(self, tmp_path):
        """Raise when an already loaded ``lumapi`` module has no file to compare."""
        lumapi_path = _lumapi_path(_make_install(tmp_path))
        sys.modules["lumapi"] = types.ModuleType("lumapi")

        with pytest.raises(RuntimeError, match=r"already loaded \(<unknown>\)"):
            lumcore._load_lumapi(lumapi_path)

    def test_removes_module_when_lumapi_fails_to_execute(self, tmp_path):
        """Do not leave a partially initialized ``lumapi`` module behind when the file raises."""
        lumapi_path = _lumapi_path(_make_install(tmp_path, lumapi_source="raise ValueError('broken lumapi')\n"))

        with pytest.raises(ValueError, match="broken lumapi"):
            lumcore._load_lumapi(lumapi_path)

        assert "lumapi" not in sys.modules


class TestBootstrapLumapi:
    """Test that ``_ensure_lumapi_loaded`` loads ``lumapi`` and exposes its names."""

    def test_binds_exports_from_installed_lumapi(self, monkeypatch, tmp_path):
        """Expose the interface names of the installed ``lumapi`` in ``ansys.lumerical.core``."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumcore._ensure_lumapi_loaded()

        lumapi_module = sys.modules["lumapi"]
        assert lumcore._lumapi_module is lumapi_module
        assert lumcore.FDTD is lumapi_module.FDTD
        assert lumcore.InteropPaths is lumapi_module.InteropPaths

    def test_export_missing_from_installed_lumapi_raises(self, monkeypatch, tmp_path):
        """Name the loaded file when the installed ``lumapi`` does not define an exported name."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumcore._ensure_lumapi_loaded()

        with pytest.raises(AttributeError, match="'SimObject' is not provided by the lumapi module at"):
            lumcore.SimObject

    def test_warns_when_install_not_found(self, monkeypatch):
        """Warn, and explain on use of an interface name, when no installation is found."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)

        with pytest.warns(UserWarning, match="Lumerical installation not found"):
            lumcore._ensure_lumapi_loaded()

        assert "lumapi" not in sys.modules
        with pytest.raises(AttributeError, match="'FDTD' is not available .* Lumerical installation not found"):
            lumcore.FDTD

    def test_warns_when_install_has_no_lumapi(self, monkeypatch, tmp_path):
        """Warn, naming the installation, when it does not ship ``api/python/lumapi.py``."""
        install_dir = _make_install(tmp_path, lumapi_source=None)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        with pytest.warns(UserWarning, match="does not contain 'api/python/lumapi.py'") as warning_records:
            lumcore._ensure_lumapi_loaded()

        assert str(install_dir) in str(warning_records[0].message)
        assert "lumapi" not in sys.modules
        with pytest.raises(AttributeError, match="does not contain 'api/python/lumapi.py'"):
            lumcore.MODE

    def test_invalid_lumerical_home_is_not_replaced_by_another_install(self, monkeypatch, tmp_path):
        """Don't load ``lumapi`` from another installation when ``LUMERICAL_HOME`` has no ``lumapi.py``."""
        valid_install_dir = _make_install(tmp_path / "defaults")
        monkeypatch.setattr(autodiscovery, "_default_install_locations", lambda: [[str(valid_install_dir.parent), ""]])
        invalid_home_dir = tmp_path / "invalid"
        invalid_home_dir.mkdir()
        monkeypatch.setenv("LUMERICAL_HOME", str(invalid_home_dir))

        with pytest.warns(UserWarning, match="Set the LUMERICAL_HOME environment variable") as warning_records:
            lumcore._ensure_lumapi_loaded()

        assert str(invalid_home_dir) in str(warning_records[0].message)
        assert "lumapi" not in sys.modules
        assert lumcore._lumapi_module is None

    def test_unknown_attribute_raises_standard_error(self):
        """Raise the standard error for names that are not ``lumapi`` exports."""
        with pytest.raises(AttributeError, match="module 'ansys.lumerical.core' has no attribute 'not_a_real_name'"):
            lumcore.not_a_real_name


class TestLoadOnFirstUse:
    """Test that ``lumapi`` is loaded when it's first used rather than when PyLumerical is imported."""

    def test_import_doesnt_load_lumapi(self, tmp_path):
        """Load ``lumapi`` on first use, not when PyLumerical is imported, in a new Python session."""
        install_dir = _make_install(tmp_path)
        script = """
import sys

import ansys.lumerical.core as lumcore

assert "lumapi" not in sys.modules
assert lumcore.FDTD is sys.modules["lumapi"].FDTD
print(sys.modules["lumapi"].marker)
"""
        env = dict(os.environ, LUMERICAL_HOME=str(install_dir))

        result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env, timeout=120)

        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == "fake-lumapi"

    def test_first_use_of_interface_name_loads_lumapi(self, monkeypatch, tmp_path):
        """Load ``lumapi`` on the first access to one of its names."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        assert lumcore.FDTD is sys.modules["lumapi"].FDTD

    def test_import_lumapi_loads_installed_lumapi(self, monkeypatch, tmp_path):
        """Load the installed ``lumapi`` when ``import lumapi`` is its first use."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumapi_module = importlib.import_module("lumapi")

        assert Path(lumapi_module.__file__).resolve() == Path(_lumapi_path(install_dir)).resolve()
        assert Path(lumapi_module.__spec__.origin).resolve() == Path(_lumapi_path(install_dir)).resolve()
        assert lumcore._lumapi_module is lumapi_module

    def test_import_lumapi_raises_when_install_not_found(self, monkeypatch):
        """Raise a descriptive ``ModuleNotFoundError`` for ``import lumapi`` when no installation is found."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)

        with pytest.warns(UserWarning), pytest.raises(ModuleNotFoundError, match="Lumerical installation not found") as exc_info:
            importlib.import_module("lumapi")

        assert exc_info.value.name == "lumapi"
        assert "lumapi" not in sys.modules

    def test_failed_load_is_retried(self, monkeypatch, tmp_path):
        """Load ``lumapi`` once an installation is chosen after a first use failed."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)
        with pytest.warns(UserWarning), pytest.raises(AttributeError, match="Lumerical installation not found"):
            lumcore.FDTD

        lumcore.set_lumerical_install(_make_install(tmp_path))

        assert lumcore.FDTD is sys.modules["lumapi"].FDTD

    def test_dir_lists_interface_names_before_loading(self):
        """List the ``lumapi`` names without loading ``lumapi``."""
        assert {"FDTD", "MODE", "set_lumerical_install"} <= set(dir(lumcore))
        assert "lumapi" not in sys.modules

    def test_unsupported_os_warns_instead_of_raising(self, monkeypatch):
        """Report an unsupported operating system as unavailable, so ``hasattr`` and ``import lumapi`` behave normally."""
        monkeypatch.setattr(platform, "system", lambda: "Darwin")
        monkeypatch.delenv("LUMERICAL_HOME", raising=False)

        with pytest.warns(UserWarning, match="Unsupported operating system.*set_lumerical_install"):
            assert not hasattr(lumcore, "FDTD")
        with pytest.warns(UserWarning), pytest.raises(ModuleNotFoundError, match="Unsupported operating system"):
            importlib.import_module("lumapi")


class TestConcurrentFirstUse:
    """Test that threads using ``lumapi`` while another thread loads it get the fully loaded module."""

    @pytest.fixture
    def slow_install(self, monkeypatch, tmp_path):
        """Fake installation whose ``lumapi.py`` pauses partway through loading until ``release`` is set."""
        sync = types.SimpleNamespace(started=threading.Event(), release=threading.Event())
        monkeypatch.setitem(sys.modules, "_lumapi_test_sync", sync)
        install_dir = _make_install(tmp_path, lumapi_source=_SLOW_FAKE_LUMAPI_SOURCE)
        lumcore.set_lumerical_install(install_dir)
        yield types.SimpleNamespace(install_dir=install_dir, **vars(sync))
        sync.release.set()

    def test_import_lumapi_waits_for_loading_in_another_thread(self, slow_install):
        """Return the loaded module, not a partly executed one, to ``import lumapi`` during loading."""
        loading_thread = _ResultThread(lambda: lumcore.FDTD)
        loading_thread.start()
        assert slow_install.started.wait(_THREAD_TIMEOUT)

        importing_thread = _ResultThread(lambda: importlib.import_module("lumapi"))
        importing_thread.start()
        importing_thread.join(0.2)
        assert importing_thread.is_alive(), "import lumapi returned before lumapi finished loading"

        slow_install.release.set()
        loading_thread.join(_THREAD_TIMEOUT)
        importing_thread.join(_THREAD_TIMEOUT)

        assert loading_thread.error is None and importing_thread.error is None
        assert importing_thread.result is lumcore._lumapi_module
        assert importing_thread.result.FDTD is loading_thread.result

    def test_import_lumopt2_waits_for_loading_in_another_thread(self, monkeypatch, tmp_path):
        """Return the bundled ``lumopt2`` to ``import lumopt2`` while another thread is finishing loading."""
        install_dir = _make_install(tmp_path)
        lumopt2_dir = _add_bundled_lumopt2(install_dir)
        lumcore.set_lumerical_install(install_dir)
        started = threading.Event()
        release = threading.Event()
        install_bundled_lumopt2_finder = lumcore._install_bundled_lumopt2_finder

        def slow_install_bundled_lumopt2_finder(bundled_lumopt2_package_dir):
            started.set()
            release.wait(_THREAD_TIMEOUT)
            install_bundled_lumopt2_finder(bundled_lumopt2_package_dir)

        monkeypatch.setattr(lumcore, "_install_bundled_lumopt2_finder", slow_install_bundled_lumopt2_finder)
        monkeypatch.setattr(sys, "path", [p for p in sys.path if not Path(p, "lumopt2").is_dir()])

        loading_thread = _ResultThread(lumcore._ensure_lumapi_loaded)
        loading_thread.start()
        assert started.wait(_THREAD_TIMEOUT)
        importing_thread = _ResultThread(lambda: importlib.import_module("lumopt2"))
        importing_thread.start()
        importing_thread.join(0.2)
        release.set()
        loading_thread.join(_THREAD_TIMEOUT)
        importing_thread.join(_THREAD_TIMEOUT)

        assert loading_thread.error is None and importing_thread.error is None
        assert Path(importing_thread.result.__file__).resolve() == (lumopt2_dir / "__init__.py").resolve()


class TestStarImport:
    """Test ``from ansys.lumerical.core import *``."""

    def test_star_import_loads_lumapi_and_exports_interface_names(self, tmp_path):
        """Load ``lumapi`` and export its interface names with ``set_lumerical_install``."""
        lumcore.set_lumerical_install(_make_install(tmp_path, lumapi_source=_FULL_FAKE_LUMAPI_SOURCE))
        namespace = {}

        exec("from ansys.lumerical.core import *", namespace)

        assert namespace["FDTD"] is sys.modules["lumapi"].FDTD
        assert set(lumcore._LUMAPI_EXPORTS) | {"autodiscovery", "set_lumerical_install"} <= set(namespace)

    def test_star_import_explains_missing_install(self, monkeypatch):
        """Raise a descriptive error when no installation is found."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)

        with pytest.warns(UserWarning), pytest.raises(AttributeError, match="Lumerical installation not found"):
            exec("from ansys.lumerical.core import *", {})


class TestReloadLumapi:
    """Test that ``importlib.reload(lumapi)`` keeps the loaded module intact."""

    @pytest.mark.parametrize("first_use", ["attribute", "import"])
    def test_reload_keeps_loaded_module(self, tmp_path, first_use):
        """Keep the module, its spec and loader, the bound names, and the path setter guard."""
        install_dir = _make_install(tmp_path / "loaded")
        lumcore.set_lumerical_install(install_dir)
        if first_use == "attribute":
            lumcore.FDTD
        else:
            importlib.import_module("lumapi")
        lumapi_module = sys.modules["lumapi"]
        fdtd_class = lumapi_module.FDTD

        assert importlib.reload(lumapi_module) is lumapi_module

        assert lumapi_module.FDTD is fdtd_class is lumcore.FDTD
        assert Path(lumapi_module.__spec__.origin).resolve() == Path(_lumapi_path(install_dir)).resolve()
        assert lumapi_module.__loader__ is lumapi_module.__spec__.loader
        with pytest.raises(RuntimeError, match="can't switch to"):
            lumapi_module.InteropPaths.setLumericalInstallPath(str(tmp_path / "other"))


class TestSetLumericalInstall:
    """Test choosing the installation with ``set_lumerical_install`` after import."""

    def test_chosen_install_takes_precedence_over_discovery(self, monkeypatch, tmp_path):
        """Load ``lumapi`` from the chosen installation instead of the discovered one."""
        discovered_install_dir = _make_install(tmp_path / "discovered")
        chosen_install_dir = _make_install(tmp_path / "chosen")
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(discovered_install_dir))

        lumcore.set_lumerical_install(chosen_install_dir)

        assert Path(lumcore._ensure_lumapi_loaded().__file__).resolve() == Path(_lumapi_path(chosen_install_dir)).resolve()

    def test_raises_for_install_without_lumapi(self, tmp_path):
        """Reject a directory without ``api/python/lumapi.py`` immediately."""
        with pytest.raises(FileNotFoundError, match="does not contain 'api/python/lumapi.py'"):
            lumcore.set_lumerical_install(tmp_path)

        assert lumcore._install_dir is None

    def test_relative_path_survives_change_of_working_directory(self, monkeypatch, tmp_path):
        """Resolve a relative installation path when it's chosen, not when ``lumapi`` is first used."""
        install_dir = _make_install(tmp_path)
        monkeypatch.chdir(tmp_path)
        lumcore.set_lumerical_install(Path(install_dir.name))
        elsewhere_dir = tmp_path / "elsewhere"
        elsewhere_dir.mkdir()
        monkeypatch.chdir(elsewhere_dir)

        assert lumcore.FDTD is sys.modules["lumapi"].FDTD
        assert Path(sys.modules["lumapi"].__file__).resolve() == Path(_lumapi_path(install_dir)).resolve()

    def test_warns_when_chosen_install_loses_lumapi(self, tmp_path):
        """Name ``set_lumerical_install()``, not ``LUMERICAL_HOME``, when the chosen installation no longer has ``lumapi.py``."""
        install_dir = _make_install(tmp_path)
        lumcore.set_lumerical_install(install_dir)
        Path(_lumapi_path(install_dir)).unlink()

        with pytest.warns(UserWarning, match=r"chosen with ansys\.lumerical\.core\.set_lumerical_install\(\)"):
            assert lumcore._ensure_lumapi_loaded() is None

    def test_raises_after_lumapi_loaded_from_other_install(self, tmp_path):
        """Refuse to switch installations once ``lumapi`` is loaded."""
        lumcore.set_lumerical_install(_make_install(tmp_path / "loaded"))
        lumcore._ensure_lumapi_loaded()

        with pytest.raises(RuntimeError, match="already loaded lumapi from"):
            lumcore.set_lumerical_install(_make_install(tmp_path / "other"))

    def test_allows_loaded_install_again(self, tmp_path):
        """Accept the installation that ``lumapi`` was already loaded from."""
        install_dir = _make_install(tmp_path)
        lumcore.set_lumerical_install(install_dir)
        lumapi_module = lumcore._ensure_lumapi_loaded()

        lumcore.set_lumerical_install(install_dir)

        assert lumcore._ensure_lumapi_loaded() is lumapi_module


class TestInstallPathSetterGuard:
    """Test that ``InteropPaths.setLumericalInstallPath()`` can't mix Lumerical releases."""

    def test_raises_for_other_install(self, tmp_path):
        """Raise instead of pointing the interop library at another installation."""
        lumcore.set_lumerical_install(_make_install(tmp_path / "loaded"))

        with pytest.raises(RuntimeError, match=r"can't switch to .*set_lumerical_install\(\)"):
            lumcore.InteropPaths.setLumericalInstallPath(str(tmp_path / "other"))

        assert lumcore.InteropPaths.LUMERICALINSTALLDIR == ""

    def test_allows_loaded_install(self, tmp_path):
        """Keep working for the installation that ``lumapi`` was loaded from."""
        install_dir = _make_install(tmp_path)
        lumcore.set_lumerical_install(install_dir)

        lumcore.InteropPaths.setLumericalInstallPath(str(install_dir))

        assert lumcore.InteropPaths.LUMERICALINSTALLDIR == str(install_dir)

    def test_keeps_class_of_caller_and_docstring(self, tmp_path):
        """Set the path on the class it's called on, and keep the docstring of the product setter."""
        install_dir = _make_install(tmp_path)
        lumcore.set_lumerical_install(install_dir)

        class InteropPathsSubclass(lumcore.InteropPaths):
            pass

        InteropPathsSubclass.setLumericalInstallPath(str(install_dir))

        assert InteropPathsSubclass.LUMERICALINSTALLDIR == str(install_dir)
        assert lumcore.InteropPaths.LUMERICALINSTALLDIR == ""
        assert lumcore.InteropPaths.setLumericalInstallPath.__doc__ == "Set the installation path."


class TestLumapiAlias:
    """Test the ``ansys.lumerical.core.lumapi`` alias module."""

    def test_alias_is_installed_lumapi(self, monkeypatch, tmp_path):
        """Return the ``lumapi`` module loaded from the installation."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))
        lumcore._ensure_lumapi_loaded()

        alias_module = importlib.import_module("ansys.lumerical.core.lumapi")

        assert alias_module is sys.modules["lumapi"]
        assert lumcore.lumapi is alias_module

    def test_alias_raises_when_lumapi_not_loaded(self, monkeypatch):
        """Raise a descriptive ``ModuleNotFoundError`` when ``lumapi`` was not loaded."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)
        with pytest.warns(UserWarning):
            lumcore._ensure_lumapi_loaded()

        with pytest.raises(ModuleNotFoundError, match="Lumerical installation not found") as exc_info:
            importlib.import_module("ansys.lumerical.core.lumapi")

        assert exc_info.value.name == "ansys.lumerical.core.lumapi"
