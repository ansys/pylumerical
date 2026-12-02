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

from pathlib import Path
import sys

import ansys.lumerical.core as lumcore
import ansys.lumerical.core.autodiscovery as autodiscovery
import ansys.lumerical.core.lumapi as lumapi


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
