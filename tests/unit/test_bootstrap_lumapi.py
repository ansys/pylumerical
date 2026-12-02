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
from pathlib import Path
import sys
import types

import pytest

import ansys.lumerical.core as lumcore
import ansys.lumerical.core.autodiscovery as autodiscovery

pytestmark = pytest.mark.usefixtures("isolated_lumapi_state")

_FAKE_LUMAPI_SOURCE = """
class InteropPaths:
    pass


class FDTD:
    pass


marker = "fake-lumapi"
"""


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
    """Test that ``_bootstrap_lumerical_environment`` loads ``lumapi`` and exposes its names."""

    def test_binds_exports_from_installed_lumapi(self, monkeypatch, tmp_path):
        """Expose the interface names of the installed ``lumapi`` in ``ansys.lumerical.core``."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumcore._bootstrap_lumerical_environment()

        lumapi_module = sys.modules["lumapi"]
        assert lumcore._lumapi_module is lumapi_module
        assert lumcore.FDTD is lumapi_module.FDTD
        assert lumcore.InteropPaths is lumapi_module.InteropPaths

    def test_export_missing_from_installed_lumapi_raises(self, monkeypatch, tmp_path):
        """Name the loaded file when the installed ``lumapi`` does not define an exported name."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumcore._bootstrap_lumerical_environment()

        with pytest.raises(AttributeError, match="'SimObject' is not provided by the lumapi module at"):
            lumcore.SimObject

    def test_warns_when_install_not_found(self, monkeypatch):
        """Warn, and explain on use of an interface name, when no installation is found."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)

        with pytest.warns(UserWarning, match="Lumerical installation not found"):
            lumcore._bootstrap_lumerical_environment()

        assert "lumapi" not in sys.modules
        with pytest.raises(AttributeError, match="'FDTD' is not available .* Lumerical installation not found"):
            lumcore.FDTD

    def test_warns_when_install_has_no_lumapi(self, monkeypatch, tmp_path):
        """Warn, naming the installation, when it does not ship ``api/python/lumapi.py``."""
        install_dir = _make_install(tmp_path, lumapi_source=None)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        with pytest.warns(UserWarning, match="does not contain 'api/python/lumapi.py'") as warning_records:
            lumcore._bootstrap_lumerical_environment()

        assert str(install_dir) in str(warning_records[0].message)
        assert "lumapi" not in sys.modules
        with pytest.raises(AttributeError, match="does not contain 'api/python/lumapi.py'"):
            lumcore.MODE

    def test_unknown_attribute_raises_standard_error(self):
        """Raise the standard error for names that are not ``lumapi`` exports."""
        with pytest.raises(AttributeError, match="module 'ansys.lumerical.core' has no attribute 'not_a_real_name'"):
            lumcore.not_a_real_name


class TestLumapiAlias:
    """Test the ``ansys.lumerical.core.lumapi`` alias module."""

    def test_alias_is_installed_lumapi(self, monkeypatch, tmp_path):
        """Return the ``lumapi`` module loaded from the installation."""
        install_dir = _make_install(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))
        lumcore._bootstrap_lumerical_environment()

        alias_module = importlib.import_module("ansys.lumerical.core.lumapi")

        assert alias_module is sys.modules["lumapi"]
        assert lumcore.lumapi is alias_module

    def test_alias_raises_when_lumapi_not_loaded(self, monkeypatch):
        """Raise a descriptive ``ModuleNotFoundError`` when ``lumapi`` was not loaded."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)
        with pytest.warns(UserWarning):
            lumcore._bootstrap_lumerical_environment()

        with pytest.raises(ModuleNotFoundError, match="Lumerical installation not found") as exc_info:
            importlib.import_module("ansys.lumerical.core.lumapi")

        assert exc_info.value.name == "ansys.lumerical.core.lumapi"
