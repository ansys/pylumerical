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

"""Test discovery of the Lumerical installation and its ``lumapi.py`` file.

These tests use fake installations and don't require Lumerical.
"""

from pathlib import Path
import platform

import pytest

import ansys.lumerical.core.autodiscovery as autodiscovery


def _make_install(install_dir, with_lumapi=True):
    """Create a fake Lumerical installation directory, optionally shipping ``api/python/lumapi.py``."""
    api_python_dir = Path(install_dir, "api", "python")
    api_python_dir.mkdir(parents=True)
    if with_lumapi:
        (api_python_dir / "lumapi.py").write_text("", encoding="utf-8")
    return str(install_dir)


@pytest.fixture
def default_locations(monkeypatch, tmp_path):
    """Search only a temporary directory for ``v###`` installations, as on Linux."""
    base_dir = tmp_path / "lumerical"
    base_dir.mkdir()
    monkeypatch.delenv("LUMERICAL_HOME", raising=False)
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(autodiscovery, "_default_install_locations", lambda: [[str(base_dir), ""]])
    return base_dir


class TestGetLumapiPath:
    """Test ``get_lumapi_path``."""

    def test_returns_lumapi_path_when_present(self, tmp_path):
        """Return ``api/python/lumapi.py`` when the installation ships it."""
        install_dir = _make_install(tmp_path / "v261")

        assert Path(autodiscovery.get_lumapi_path(install_dir)) == Path(install_dir, "api", "python", "lumapi.py").resolve()

    def test_returns_none_when_lumapi_missing(self, tmp_path):
        """Return ``None`` when ``api/python`` exists without ``lumapi.py``."""
        install_dir = _make_install(tmp_path / "v261", with_lumapi=False)

        assert autodiscovery.get_lumapi_path(install_dir) is None

    def test_returns_none_when_api_python_missing(self, tmp_path):
        """Return ``None`` when the installation has no ``api/python`` directory."""
        assert autodiscovery.get_lumapi_path(tmp_path) is None

    def test_returns_none_when_install_dir_is_none(self):
        """Return ``None`` when no installation directory is given."""
        assert autodiscovery.get_lumapi_path(None) is None


class TestLocateLumericalInstall:
    """Test ``locate_lumerical_install``."""

    def test_uses_lumerical_home_with_lumapi(self, monkeypatch, tmp_path, default_locations):
        """Use ``LUMERICAL_HOME`` when it contains ``api/python/lumapi.py``."""
        _make_install(default_locations / "v261")
        home_dir = _make_install(tmp_path / "custom")
        monkeypatch.setenv("LUMERICAL_HOME", home_dir)

        assert autodiscovery.locate_lumerical_install() == home_dir

    def test_ignores_lumerical_home_without_lumapi(self, monkeypatch, tmp_path, default_locations):
        """Warn and fall back to the default locations when ``LUMERICAL_HOME`` has no ``lumapi.py``."""
        default_install_dir = _make_install(default_locations / "v261")
        stale_home_dir = tmp_path / "stale"
        stale_home_dir.mkdir()
        monkeypatch.setenv("LUMERICAL_HOME", str(stale_home_dir))

        with pytest.warns(UserWarning, match="Ignoring LUMERICAL_HOME"):
            assert autodiscovery.locate_lumerical_install() == default_install_dir

    def test_selects_newest_install(self, default_locations):
        """Select the newest supported release in the default locations."""
        _make_install(default_locations / "v251")
        newest_install_dir = _make_install(default_locations / "v261")

        assert autodiscovery.locate_lumerical_install() == newest_install_dir

    def test_uninstalled_newer_release_does_not_hide_older_install(self, default_locations):
        """Skip a newer release directory left without ``lumapi.py`` by an uninstall."""
        installed_dir = _make_install(default_locations / "v251")
        _make_install(default_locations / "v261", with_lumapi=False)

        assert autodiscovery.locate_lumerical_install() == installed_dir

    def test_ignores_releases_older_than_minimum(self, default_locations):
        """Ignore releases older than the minimum supported release."""
        _make_install(default_locations / "v211")

        assert autodiscovery.locate_lumerical_install() is None

    def test_returns_none_when_no_install(self, default_locations):
        """Return ``None`` when no installation is found."""
        assert autodiscovery.locate_lumerical_install() is None

    def test_raises_on_unsupported_os(self, monkeypatch):
        """Raise on operating systems other than Windows and Linux."""
        monkeypatch.delenv("LUMERICAL_HOME", raising=False)
        monkeypatch.setattr(platform, "system", lambda: "Darwin")

        with pytest.raises(RuntimeError, match="Unsupported operating system"):
            autodiscovery.locate_lumerical_install()
