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

These tests use fake installations and a fake Windows registry, and don't require Lumerical.
"""

import os
from pathlib import Path
import platform
import sys
from types import SimpleNamespace

import pytest

import ansys.lumerical.core.autodiscovery as autodiscovery


def _make_install(install_dir, with_lumapi=True):
    """Create a fake Lumerical installation directory, optionally shipping ``api/python/lumapi.py``."""
    api_python_dir = Path(install_dir, "api", "python")
    api_python_dir.mkdir(parents=True)
    if with_lumapi:
        (api_python_dir / "lumapi.py").write_text("", encoding="utf-8")
    return str(install_dir)


class _FakeKey:
    """Open registry key holding either subkey names or an ``installFolder`` value."""

    def __init__(self, subkey_names=(), install_folder=None):
        self.subkey_names = list(subkey_names)
        self.install_folder = install_folder

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


class _FakeWinreg:
    r"""Stand-in for ``winreg`` that serves ``HKLM\SOFTWARE\ANSYS, Inc.`` subkeys from ``install_folders``.

    Map a subkey name to ``None`` to create a key without an ``installFolder`` value.
    """

    HKEY_LOCAL_MACHINE = "HKEY_LOCAL_MACHINE"
    KEY_READ = 0x20019
    KEY_WOW64_64KEY = 0x0100

    def __init__(self):
        self.install_folders = {}
        self.access_requested = []

    def OpenKey(self, key, sub_key, reserved=0, access=KEY_READ):  # noqa: N802
        self.access_requested.append(access)
        if key == self.HKEY_LOCAL_MACHINE:
            if sub_key != r"SOFTWARE\ANSYS, Inc." or not self.install_folders:
                raise FileNotFoundError(sub_key)
            return _FakeKey(subkey_names=self.install_folders)
        return _FakeKey(install_folder=self.install_folders[sub_key])

    def EnumKey(self, key, index):  # noqa: N802
        if index >= len(key.subkey_names):
            raise OSError("No more data is available")
        return key.subkey_names[index]

    def QueryValueEx(self, key, value_name):  # noqa: N802
        if value_name != "installFolder" or key.install_folder is None:
            raise FileNotFoundError(value_name)
        return key.install_folder, 1


@pytest.fixture
def clean_environment(monkeypatch):
    """Remove ``LUMERICAL_HOME`` and ``AWP_ROOT###`` so only the locations set up by a test are searched."""
    monkeypatch.delenv("LUMERICAL_HOME", raising=False)
    for name in list(os.environ):
        if name.upper().startswith("AWP_ROOT"):
            monkeypatch.delenv(name)


def _use_default_locations(monkeypatch, root_dir):
    """Search ``<root_dir>/lumerical/v###`` and ``<root_dir>/ansys_inc/v###/Lumerical`` as the default locations."""
    locations = SimpleNamespace(lumerical=root_dir / "lumerical", ansys_inc=root_dir / "ansys_inc")
    locations.lumerical.mkdir(parents=True)
    locations.ansys_inc.mkdir(parents=True)
    monkeypatch.setattr(
        autodiscovery,
        "_default_install_locations",
        lambda: [[str(locations.lumerical), ""], [str(locations.ansys_inc), "Lumerical"]],
    )
    return locations


@pytest.fixture
def linux(monkeypatch, tmp_path, clean_environment):
    """Run discovery as on Linux, with temporary default locations."""
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    return _use_default_locations(monkeypatch, tmp_path / "defaults")


@pytest.fixture
def windows(monkeypatch, tmp_path, clean_environment):
    """Run discovery as on Windows, with temporary default locations and a fake registry."""
    monkeypatch.setattr(platform, "system", lambda: "Windows")
    locations = _use_default_locations(monkeypatch, tmp_path / "defaults")
    locations.registry = _FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", locations.registry)
    return locations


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


class TestDefaultInstallLocations:
    """Test the default installation locations, which follow the Lumerical and Ansys installers."""

    def test_windows_uses_program_files_variable(self, monkeypatch):
        """Search the Lumerical and Ansys installer directories under ``%ProgramFiles%``."""
        monkeypatch.setattr(platform, "system", lambda: "Windows")
        monkeypatch.setenv("ProgramFiles", r"D:\Program Files")

        assert autodiscovery._default_install_locations() == [
            [r"D:\Program Files\Lumerical", ""],
            [r"D:\Program Files\ANSYS Inc", "Lumerical"],
        ]

    def test_windows_defaults_to_c_program_files(self, monkeypatch):
        r"""Use ``C:\Program Files`` when ``%ProgramFiles%`` isn't set."""
        monkeypatch.setattr(platform, "system", lambda: "Windows")
        monkeypatch.delenv("ProgramFiles", raising=False)

        assert autodiscovery._default_install_locations() == [
            [r"C:\Program Files\Lumerical", ""],
            [r"C:\Program Files\ANSYS Inc", "Lumerical"],
        ]

    def test_linux_locations(self, monkeypatch, tmp_path):
        """Search the Lumerical installer directory and the usual Ansys installer directories."""
        monkeypatch.setattr(platform, "system", lambda: "Linux")
        monkeypatch.setenv("HOME", str(tmp_path))

        assert autodiscovery._default_install_locations() == [
            ["/opt/lumerical", ""],
            ["/usr/ansys_inc", "Lumerical"],
            ["/ansys_inc", "Lumerical"],
            [str(tmp_path / "Ansys" / "ansys_inc"), "Lumerical"],
        ]

    def test_linux_skips_home_location_without_home_directory(self, monkeypatch):
        """Skip ``~/Ansys/ansys_inc`` when the home directory can't be determined."""
        monkeypatch.setattr(platform, "system", lambda: "Linux")

        def expanduser(path):
            raise RuntimeError("Could not determine home directory.")

        monkeypatch.setattr(Path, "expanduser", expanduser)

        assert autodiscovery._default_install_locations() == [
            ["/opt/lumerical", ""],
            ["/usr/ansys_inc", "Lumerical"],
            ["/ansys_inc", "Lumerical"],
        ]


@pytest.mark.parametrize(
    ("path", "release"),
    [
        ("C:\\Program Files\\ANSYS Inc\\v271\\Lumerical\\", 271),
        ("C:\\Program Files\\Lumerical\\v252\\", 252),
        ("/opt/lumerical/v261", 261),
        ("D:\\Tools\\Lumerical\\", None),
    ],
)
def test_release_from_path(path, release):
    """Read the release from the last ``v###`` component of a Windows or Linux path."""
    assert autodiscovery._release_from_path(path) == release


class TestLocateLumericalInstall:
    """Test ``locate_lumerical_install`` with the Linux default locations."""

    def test_uses_lumerical_home_with_lumapi(self, monkeypatch, tmp_path, linux):
        """Use ``LUMERICAL_HOME`` when it contains ``api/python/lumapi.py``, even if a newer release is installed."""
        _make_install(linux.lumerical / "v271")
        home_dir = _make_install(tmp_path / "custom")
        monkeypatch.setenv("LUMERICAL_HOME", home_dir)

        assert autodiscovery.locate_lumerical_install() == home_dir

    def test_lumerical_home_without_lumapi_is_not_replaced(self, monkeypatch, tmp_path, linux):
        """Return ``LUMERICAL_HOME`` without ``lumapi.py`` instead of silently using another installation."""
        _make_install(linux.lumerical / "v261")
        stale_home_dir = tmp_path / "stale"
        stale_home_dir.mkdir()
        monkeypatch.setenv("LUMERICAL_HOME", str(stale_home_dir))

        assert autodiscovery.locate_lumerical_install() == str(stale_home_dir)

    def test_selects_newest_install(self, linux):
        """Select the newest supported release in the default locations."""
        _make_install(linux.lumerical / "v251")
        newest_install_dir = _make_install(linux.lumerical / "v261")

        assert autodiscovery.locate_lumerical_install() == newest_install_dir

    def test_finds_ansys_installer_layout(self, linux):
        """Find ``<base>/v###/Lumerical``, the layout created by the Ansys installer."""
        install_dir = _make_install(linux.ansys_inc / "v271" / "Lumerical")

        assert autodiscovery.locate_lumerical_install() == install_dir

    def test_selects_newest_install_across_layouts(self, linux):
        """Compare releases from the Lumerical and Ansys installer layouts."""
        _make_install(linux.lumerical / "v261")
        newest_install_dir = _make_install(linux.ansys_inc / "v271" / "Lumerical")

        assert autodiscovery.locate_lumerical_install() == newest_install_dir

    def test_uninstalled_newer_release_does_not_hide_older_install(self, linux):
        """Skip a newer release directory left without ``lumapi.py`` by an uninstall."""
        installed_dir = _make_install(linux.lumerical / "v251")
        _make_install(linux.lumerical / "v261", with_lumapi=False)

        assert autodiscovery.locate_lumerical_install() == installed_dir

    def test_ignores_releases_older_than_minimum(self, linux):
        """Ignore releases older than the minimum supported release."""
        _make_install(linux.lumerical / "v211")

        assert autodiscovery.locate_lumerical_install() is None

    def test_ignores_non_release_directories(self, linux):
        """Ignore directories whose names aren't exactly ``v###``."""
        _make_install(linux.lumerical / "v271_backup")

        assert autodiscovery.locate_lumerical_install() is None

    def test_skips_missing_default_locations(self, monkeypatch, tmp_path, linux):
        """Skip default locations that don't exist on the machine."""
        installed_dir = _make_install(linux.lumerical / "v261")
        monkeypatch.setattr(
            autodiscovery,
            "_default_install_locations",
            lambda: [[str(tmp_path / "missing"), "Lumerical"], [str(linux.lumerical), ""]],
        )

        assert autodiscovery.locate_lumerical_install() == installed_dir

    def test_returns_none_when_no_install(self, linux):
        """Return ``None`` when no installation is found."""
        assert autodiscovery.locate_lumerical_install() is None

    def test_raises_on_unsupported_os(self, monkeypatch):
        """Raise on operating systems other than Windows and Linux."""
        monkeypatch.delenv("LUMERICAL_HOME", raising=False)
        monkeypatch.setattr(platform, "system", lambda: "Darwin")

        with pytest.raises(RuntimeError, match="Unsupported operating system"):
            autodiscovery.locate_lumerical_install()


class TestAwpRoot:
    """Test discovery through the ``AWP_ROOT###`` variables set by the Ansys installer."""

    def test_uses_awp_root_outside_default_locations(self, monkeypatch, tmp_path, linux):
        """Find ``<AWP_ROOT###>/Lumerical`` in a custom Ansys installation directory."""
        install_dir = _make_install(tmp_path / "custom" / "v271" / "Lumerical")
        monkeypatch.setenv("AWP_ROOT271", str(tmp_path / "custom" / "v271"))

        assert autodiscovery.locate_lumerical_install() == install_dir

    def test_newer_default_install_beats_older_awp_root(self, monkeypatch, tmp_path, linux):
        """Select the newest release, whichever location it was found in."""
        _make_install(tmp_path / "custom" / "v261" / "Lumerical")
        monkeypatch.setenv("AWP_ROOT261", str(tmp_path / "custom" / "v261"))
        newest_install_dir = _make_install(linux.lumerical / "v271")

        assert autodiscovery.locate_lumerical_install() == newest_install_dir

    def test_ignores_awp_root_without_lumerical(self, monkeypatch, tmp_path, linux):
        """Skip an Ansys installation that doesn't include Lumerical."""
        (tmp_path / "custom" / "v271").mkdir(parents=True)
        monkeypatch.setenv("AWP_ROOT271", str(tmp_path / "custom" / "v271"))
        installed_dir = _make_install(linux.lumerical / "v261")

        assert autodiscovery.locate_lumerical_install() == installed_dir

    def test_ignores_awp_root_older_than_minimum(self, monkeypatch, tmp_path, linux):
        """Ignore ``AWP_ROOT###`` for releases older than the minimum supported release."""
        _make_install(tmp_path / "custom" / "v211" / "Lumerical")
        monkeypatch.setenv("AWP_ROOT211", str(tmp_path / "custom" / "v211"))

        assert autodiscovery.locate_lumerical_install() is None


class TestWindowsRegistry:
    r"""Test discovery through the ``HKLM\SOFTWARE\ANSYS, Inc.\Lumerical[ v###]`` registry keys."""

    def test_uses_versioned_key_outside_default_locations(self, tmp_path, windows):
        """Use a custom installation directory, taking the release from the key name."""
        install_dir = _make_install(tmp_path / "Custom Lumerical")
        windows.registry.install_folders["Lumerical v271"] = install_dir

        assert autodiscovery.locate_lumerical_install() == install_dir

    def test_permanent_key_does_not_hide_newer_release(self, tmp_path, windows):
        """Select the newest release when the permanent key names an older release installed last."""
        older_install_dir = _make_install(tmp_path / "Lumerical" / "v261")
        newer_install_dir = _make_install(tmp_path / "Lumerical" / "v271")
        windows.registry.install_folders.update(
            {
                "Lumerical": older_install_dir,
                "Lumerical v261": older_install_dir,
                "Lumerical v271": newer_install_dir,
            }
        )

        assert autodiscovery.locate_lumerical_install() == newer_install_dir

    def test_newer_default_install_beats_older_registry_install(self, tmp_path, windows):
        """Compare registry releases with the releases in the default locations."""
        windows.registry.install_folders["Lumerical v261"] = _make_install(tmp_path / "Custom Lumerical")
        newest_install_dir = _make_install(windows.ansys_inc / "v271" / "Lumerical")

        assert autodiscovery.locate_lumerical_install() == newest_install_dir

    def test_skips_uninstalled_registry_folder(self, tmp_path, windows):
        """Skip the permanent key when it names a release that was uninstalled."""
        windows.registry.install_folders["Lumerical"] = _make_install(tmp_path / "Lumerical" / "v271", with_lumapi=False)
        installed_dir = _make_install(windows.lumerical / "v261")

        assert autodiscovery.locate_lumerical_install() == installed_dir

    def test_permanent_key_without_release_is_last_resort(self, tmp_path, windows):
        """Use a permanent key without ``v###`` in its folder only when no known release is found."""
        install_dir = _make_install(tmp_path / "Custom Lumerical")
        windows.registry.install_folders["Lumerical"] = install_dir

        assert autodiscovery.locate_lumerical_install() == install_dir

        known_release_dir = _make_install(windows.lumerical / "v251")

        assert autodiscovery.locate_lumerical_install() == known_release_dir

    def test_ignores_unrelated_keys_and_keys_without_install_folder(self, tmp_path, windows):
        """Ignore other Ansys products and Lumerical keys without an ``installFolder`` value."""
        windows.registry.install_folders.update(
            {
                "OpticStudio 2026 R1.00": _make_install(tmp_path / "OpticStudio" / "v271"),
                "Lumerical v271": None,
            }
        )

        assert autodiscovery.locate_lumerical_install() is None

    def test_strips_quotes_written_by_ansys_installer(self, tmp_path, windows):
        """Use a folder that the Ansys installer wrote in double quotes."""
        install_dir = _make_install(tmp_path / "ANSYS Inc" / "v271" / "Lumerical")
        windows.registry.install_folders["Lumerical v271"] = f'"{install_dir}"'

        assert autodiscovery.locate_lumerical_install() == install_dir

    def test_ignores_empty_and_non_text_values(self, monkeypatch, tmp_path, windows):
        """Ignore empty and non-text ``installFolder`` values instead of searching the working directory."""
        monkeypatch.chdir(_make_install(tmp_path / "cwd"))
        windows.registry.install_folders.update({"Lumerical v271": ' "" ', "Lumerical v261": 261})

        assert autodiscovery.locate_lumerical_install() is None

    def test_reads_64_bit_registry_view(self, tmp_path, windows):
        """Read the 64-bit registry view, where the 64-bit Lumerical installers write their keys."""
        windows.registry.install_folders["Lumerical v271"] = _make_install(tmp_path / "Custom Lumerical")

        autodiscovery.locate_lumerical_install()

        assert windows.registry.access_requested
        assert all(access & _FakeWinreg.KEY_WOW64_64KEY for access in windows.registry.access_requested)

    def test_missing_registry_key_falls_back_to_default_locations(self, windows):
        """Search the default locations when the registry has no Ansys key."""
        installed_dir = _make_install(windows.lumerical / "v261")

        assert autodiscovery.locate_lumerical_install() == installed_dir
