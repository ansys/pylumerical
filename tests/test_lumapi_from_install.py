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

"""Test that PyLumerical uses the ``lumapi`` module shipped with the Lumerical installation."""

import os
from pathlib import Path
import platform
import subprocess
import sys

import pytest

import ansys.lumerical.core as lumcore
import ansys.lumerical.core.autodiscovery as autodiscovery
import ansys.lumerical.core.lumapi as lumapi


def _install_build_number(install_dir):
    """Return ``BUILDNUMBER`` from the installation's ``VERSION`` file, or ``None`` if it isn't there."""
    version_file = Path(install_dir, "VERSION")
    if not version_file.is_file():
        return None
    for line in version_file.read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == "BUILDNUMBER":
            return value.strip()
    return None


@pytest.mark.skipif(
    platform.system() != "Linux" or "LUMERICAL_HOME" in os.environ,
    reason="Checks discovery in the default Linux installation locations, as in the CI container.",
)
def test_installation_found_in_default_location():
    """Find the installation by searching the default locations when ``LUMERICAL_HOME`` isn't set."""
    install_dir = Path(autodiscovery.locate_lumerical_install())
    default_bases = [Path(base) for base, _ in autodiscovery._default_install_locations()]

    assert any(install_dir.is_relative_to(base) for base in default_bases)


def test_set_lumerical_install_in_new_session(tmp_path):
    """Choose the installation after import in a new Python session and open an FDTD session from it."""
    install_dir = autodiscovery.locate_lumerical_install()
    script = f"""
import sys

import ansys.lumerical.core as lumapi

assert "lumapi" not in sys.modules
lumapi.set_lumerical_install({install_dir!r})
lumapi.InteropPaths.setLumericalInstallPath({install_dir!r})
with lumapi.FDTD(hide=True) as fdtd:
    fdtd.eval("x = 2;")
    assert fdtd.getv("x") == 2.0
print(sys.modules["lumapi"].__file__)
"""
    env = dict(os.environ, LUMERICAL_HOME=str(tmp_path))

    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env, timeout=600)

    assert result.returncode == 0, result.stderr
    assert Path(result.stdout.strip().splitlines()[-1]).resolve() == Path(autodiscovery.get_lumapi_path(install_dir)).resolve()


def test_imports_without_api_python_on_sys_path():
    """Import ``lumapi`` and the bundled ``lumopt2`` from the installation when ``api/python`` isn't on ``sys.path``.

    The Python shipped with Lumerical puts ``api/python`` on ``sys.path``, which would hide a failure of
    PyLumerical to find these modules, so the test removes it as in any other Python environment.
    """
    install_dir = autodiscovery.locate_lumerical_install()
    api_python_dir = Path(autodiscovery.get_lumerical_api_python_path(install_dir))
    bundled_lumopt2_dir = lumcore._get_bundled_lumopt2_package_dir(install_dir)
    script = f"""
from pathlib import Path
import sys

api_python_dir = Path({str(api_python_dir)!r})
sys.path[:] = [p for p in sys.path if not p or Path(p).resolve() != api_python_dir]

import ansys.lumerical.core

assert "lumapi" not in sys.modules
import lumapi
print(lumapi.__file__)
if {bundled_lumopt2_dir is not None}:
    import lumopt2
    print(lumopt2.__file__)
assert all(not p or Path(p).resolve() != api_python_dir for p in sys.path)
"""

    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=600)

    assert result.returncode == 0, result.stderr
    printed_paths = [Path(line).resolve() for line in result.stdout.strip().splitlines()]
    assert printed_paths[0] == api_python_dir / "lumapi.py"
    if bundled_lumopt2_dir is not None:
        assert printed_paths[1] == Path(bundled_lumopt2_dir, "__init__.py")


def test_install_path_setter_rejects_other_installation(tmp_path):
    """Refuse to point the interop library of the product ``lumapi`` at another installation."""
    interop_library_dir = lumapi.InteropPaths.INTEROPLIBDIR

    with pytest.raises(RuntimeError, match="can't switch to"):
        lumapi.InteropPaths.setLumericalInstallPath(str(tmp_path))

    assert lumapi.InteropPaths.INTEROPLIBDIR == interop_library_dir


def test_session_runs_from_discovered_installation():
    """Open an FDTD session and check that it runs the product from the discovered installation."""
    install_dir = Path(autodiscovery.locate_lumerical_install()).resolve()

    with lumapi.FDTD(hide=True) as fdtd:
        fdtd.putv("x", 2.0)
        fdtd.eval("y = x + 3; product_version = version;")

        assert fdtd.getv("y") == 5.0
        assert Path(lumapi.InteropPaths.LUMERICALINSTALLDIR).resolve() == install_dir
        interop_library = Path(lumapi.InteropPaths.INTEROPLIB).resolve()
        assert interop_library.parent == install_dir / "api" / "python"

        build_number = _install_build_number(install_dir)
        if build_number is not None:
            assert fdtd.getv("product_version").split(".")[-1] == build_number

        if platform.system() == "Linux":
            assert str(interop_library) in Path("/proc/self/maps").read_text(encoding="utf-8")


def test_lumapi_loaded_from_installation():
    """Load ``lumapi.py`` from the discovered installation and share one module under every name."""
    install_dir = autodiscovery.locate_lumerical_install()

    assert Path(lumapi.__file__).resolve() == Path(autodiscovery.get_lumapi_path(install_dir)).resolve()
    assert sys.modules["lumapi"] is lumapi
    assert lumcore._lumapi_module is lumapi
    assert "ansys.api.lumerical" not in sys.modules


def test_interop_library_directory_is_installation_api_python():
    """Resolve the interop library from the installation's ``api/python`` directory."""
    install_dir = autodiscovery.locate_lumerical_install()

    assert Path(lumapi.InteropPaths.INTEROPLIBDIR).resolve() == Path(install_dir, "api", "python").resolve()


def test_interface_classes_come_from_installed_lumapi():
    """Expose the installed ``lumapi`` interface classes from ``ansys.lumerical.core``."""
    for name in ("FDTD", "MODE", "DEVICE", "INTERCONNECT", "InteropPaths", "SimObject", "SimObjectId", "SimObjectResults"):
        assert getattr(lumcore, name) is getattr(lumapi, name)
