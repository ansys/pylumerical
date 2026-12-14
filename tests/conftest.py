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
"""Define configurations to be shared across test files."""

import importlib
import sys

import pytest

import ansys.lumerical.core as lumcore


def _lumapi():
    """Return the ``lumapi`` module loaded from the Lumerical installation.

    Imported on use so that tests which do not need Lumerical can be collected without an installation.
    """
    return importlib.import_module("ansys.lumerical.core.lumapi")


@pytest.fixture
def isolated_lumapi_state():
    """Let a test load ``lumapi`` again from scratch without leaking state into other tests.

    Snapshots, clears, and afterwards restores the ``lumapi`` and ``lumopt2`` modules and
    their ``ansys.lumerical.core`` aliases, the installation chosen with
    ``set_lumerical_install()``, the names that loading ``lumapi`` binds in
    ``ansys.lumerical.core``, and ``sys.meta_path``.

    Tests using this fixture must set these ``sys.modules`` entries directly rather than with
    ``monkeypatch``. Depending on fixture order, a ``monkeypatch`` undo can run after this
    fixture restores the entries and delete them again.
    """
    module_names = ("lumapi", "lumopt2", "ansys.lumerical.core.lumapi", "ansys.lumerical.core.lumopt2")
    core_names = (
        *lumcore._LUMAPI_EXPORTS,
        "lumapi",
        "lumopt2",
        "_install_dir",
        "_lumapi_module",
        "_lumapi_spec",
        "_lumapi_unavailable_message",
    )
    core_namespace = vars(lumcore)

    saved_modules = {name: sys.modules[name] for name in module_names if name in sys.modules}
    saved_core = {name: core_namespace[name] for name in core_names if name in core_namespace}
    saved_meta_path = list(sys.meta_path)

    for name in module_names:
        sys.modules.pop(name, None)
    for name in core_names:
        core_namespace.pop(name, None)
    core_namespace["_install_dir"] = None
    core_namespace["_lumapi_module"] = None
    core_namespace["_lumapi_spec"] = None
    core_namespace["_lumapi_unavailable_message"] = lumcore._INSTALL_NOT_FOUND_MESSAGE
    sys.meta_path[:] = [finder for finder in saved_meta_path if not isinstance(finder, lumcore._BundledLumopt2Finder)]

    yield

    for name in module_names:
        sys.modules.pop(name, None)
    sys.modules.update(saved_modules)
    for name in core_names:
        core_namespace.pop(name, None)
    core_namespace.update(saved_core)
    sys.meta_path[:] = saved_meta_path


@pytest.fixture(scope="module")
def setup_interconnect():
    """Set up and tear down interconnect."""
    print("\n--> Setup")
    intc = _lumapi().open("interconnect", hide=True)
    yield intc
    print("\n--> Teardown")
    intc.close()


@pytest.fixture(scope="module")
def setup_fdtd():
    """Set up and tear down FDTD."""
    print("\n--> Setup")
    fdtd = _lumapi().FDTD(hide=True)
    yield fdtd
    print("\n--> Teardown")
    fdtd.close()


@pytest.fixture(scope="module")
def setup_fdtd_with_addfdtd():
    """Set up, add, and tear down FDTD."""
    print("\n--> Setup")
    fdtd = _lumapi().FDTD(hide=True)
    fdtd.addfdtd()
    yield fdtd
    print("\n--> Teardown")
    fdtd.close()


@pytest.fixture(scope="module")
def setup_fdtd_with_groups():
    """Set up and tear down FDTD with additional groups."""
    print("\n--> Setup")
    fdtd = _lumapi().FDTD(hide=True)
    fdtd.addassemblygroup({"name": "assembly_grp"})
    fdtd.addcircle()
    fdtd.addtogroup("assembly_grp")
    yield fdtd
    print("\n--> Teardown")
    fdtd.close()


@pytest.fixture(scope="module")
def setup_device():
    """Set up and tear down DEVICE."""
    print("\n--> Setup")
    device = _lumapi().DEVICE(hide=True)
    yield device
    print("\n--> Teardown")
    device.close()


@pytest.fixture(scope="module")
def setup_mode():
    """Set up and tear down MODE."""
    print("\n--> Setup")
    mode = _lumapi().MODE(hide=True)
    yield mode
    print("\n--> Teardown")
    mode.close()
