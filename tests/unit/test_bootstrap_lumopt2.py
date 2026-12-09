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

"""Test bootstrap helpers for bundled ``lumopt2`` support."""

import importlib
from pathlib import Path
import sys
import types

import pytest

import ansys.lumerical.core as lumcore
import ansys.lumerical.core.autodiscovery as autodiscovery


def _meta_path_without_lumopt2_finders():
    """Return ``sys.meta_path`` without the PyLumerical finders that resolve ``lumopt2``."""
    return [finder for finder in sys.meta_path if not isinstance(finder, (lumcore._BundledLumopt2Finder, lumcore._LumapiFinder))]


def _make_install_with_lumapi(tmp_path):
    """Create a fake Lumerical installation that ships ``api/python/lumapi.py``."""
    install_dir = tmp_path / "v261"
    api_python_dir = install_dir / "api" / "python"
    api_python_dir.mkdir(parents=True)
    (api_python_dir / "lumapi.py").write_text("class FDTD:\n    pass\n", encoding="utf-8")
    return install_dir


class TestBootstrapLumopt2:
    """Test import bootstrap helpers for ``lumopt2`` compatibility."""

    def test_get_lumerical_api_python_path_when_available(self, tmp_path):
        """Return ``api/python`` when it exists under the install directory."""
        install_dir = tmp_path / "v261"
        api_python_dir = install_dir / "api" / "python"
        api_python_dir.mkdir(parents=True)

        returned_path = autodiscovery.get_lumerical_api_python_path(install_dir)

        assert Path(returned_path) == api_python_dir.resolve()

    def test_get_lumerical_api_python_path_when_missing(self, tmp_path):
        """Return ``None`` when ``api/python`` does not exist."""
        install_dir = tmp_path / "v261"
        install_dir.mkdir()

        assert autodiscovery.get_lumerical_api_python_path(install_dir) is None

    def test_get_lumerical_api_python_path_when_none(self):
        """Return ``None`` when the install directory is ``None``."""
        assert autodiscovery.get_lumerical_api_python_path(None) is None

    def test_get_bundled_lumopt2_package_dir_when_available(self, tmp_path):
        """Return bundled ``lumopt2`` package path when present."""
        install_dir = tmp_path / "v261"
        bundled_lumopt2_dir = install_dir / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")

        assert Path(lumcore._get_bundled_lumopt2_package_dir(str(install_dir))) == bundled_lumopt2_dir.resolve()

    def test_get_bundled_lumopt2_package_dir_when_missing(self, tmp_path):
        """Return ``None`` when bundled ``lumopt2`` package is absent."""
        install_dir = tmp_path / "v261"
        (install_dir / "api" / "python").mkdir(parents=True)

        assert lumcore._get_bundled_lumopt2_package_dir(str(install_dir)) is None

    def test_validate_lumopt2_origin_fail_fast_on_conflict(self, monkeypatch, tmp_path):
        """Raise when ``lumopt2`` was imported from a non-bundled location."""
        conflicting_module = types.ModuleType("lumopt2")
        conflicting_module.__file__ = "C:/fake/path/lumopt2/__init__.py"
        monkeypatch.setitem(sys.modules, "lumopt2", conflicting_module)

        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")

        with pytest.raises(RuntimeError, match="A different 'lumopt2' module is already loaded"):
            lumcore._validate_lumopt2_origin(str(bundled_lumopt2_dir))

    def test_validate_lumopt2_origin_allows_bundled_module(self, monkeypatch, tmp_path):
        """Allow ``lumopt2`` when imported from bundled ``api/python``."""
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        module_file = bundled_lumopt2_dir / "__init__.py"
        module_file.write_text("x = 1\n", encoding="utf-8")

        bundled_module = types.ModuleType("lumopt2")
        bundled_module.__file__ = str(module_file.resolve())
        monkeypatch.setitem(sys.modules, "lumopt2", bundled_module)

        lumcore._validate_lumopt2_origin(str(bundled_lumopt2_dir))

        assert sys.modules.get("lumopt2") is bundled_module

    def test_validate_lumopt2_origin_rejects_sibling_prefix_collision(self, monkeypatch, tmp_path):
        """Reject a ``lumopt2`` loaded from a sibling dir that shares a prefix with bundled dir.

        Regression test: comparing normalized paths via ``startswith`` without a trailing
        separator previously allowed ``.../lumopt2_backup/__init__.py`` to appear to be
        nested under ``.../lumopt2`` and pass the origin check.
        """
        api_python_dir = tmp_path / "v261" / "api" / "python"
        bundled_lumopt2_dir = api_python_dir / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 'bundled'\n", encoding="utf-8")

        sibling_lumopt2_dir = api_python_dir / "lumopt2_backup"
        sibling_lumopt2_dir.mkdir(parents=True)
        sibling_init = sibling_lumopt2_dir / "__init__.py"
        sibling_init.write_text("x = 'sibling'\n", encoding="utf-8")

        conflicting_module = types.ModuleType("lumopt2")
        conflicting_module.__file__ = str(sibling_init.resolve())
        monkeypatch.setitem(sys.modules, "lumopt2", conflicting_module)

        with pytest.raises(RuntimeError, match="A different 'lumopt2' module is already loaded"):
            lumcore._validate_lumopt2_origin(str(bundled_lumopt2_dir))

    def test_finder_ignores_other_modules(self, tmp_path):
        """Finder ignores imports that are not lumopt2."""
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")
        finder = lumcore._BundledLumopt2Finder(str(bundled_lumopt2_dir))
        assert finder.find_spec("numpy", None, None) is None

    def test_finder_raises_when_bundled_module_missing(self, tmp_path):
        """Finder raises when bundled lumopt2 is absent."""
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        finder = lumcore._BundledLumopt2Finder(str(bundled_lumopt2_dir))

        with pytest.raises(ModuleNotFoundError, match="may not include lumopt2"):
            finder.find_spec("lumopt2", None, None)

    def test_finder_returns_package_spec_with_bundled_search_locations(self, tmp_path):
        """Finder returns a package spec that constrains submodule lookup to the bundled dir."""
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        package_init = bundled_lumopt2_dir / "__init__.py"
        package_init.write_text("x = 1\n", encoding="utf-8")

        finder = lumcore._BundledLumopt2Finder(str(bundled_lumopt2_dir))

        package_spec = finder.find_spec("lumopt2", None, None)

        # Compare resolved paths: on macOS ``tmp_path`` sits under ``/var/folders`` which is a
        # symlink to ``/private/var/folders``. ``_BundledLumopt2Finder.__init__`` resolves the
        # directory, so the spec's paths end up under the resolved prefix.
        assert package_spec is not None
        assert package_spec.origin == str(package_init.resolve())
        assert list(package_spec.submodule_search_locations) == [str(bundled_lumopt2_dir.resolve())]

    def test_finder_defers_submodules_to_path_finder(self, tmp_path):
        """Finder returns ``None`` for lumopt2 submodules so Python's PathFinder handles them.

        ``lumopt2.__path__`` is set by ``find_spec("lumopt2", ...)`` to ``[bundled_dir]``,
        so deferring keeps submodule resolution constrained to the bundled package without
        the finder having to reimplement path-based search.
        """
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")
        (bundled_lumopt2_dir / "core.py").write_text("y = 1\n", encoding="utf-8")

        finder = lumcore._BundledLumopt2Finder(str(bundled_lumopt2_dir))

        assert finder.find_spec("lumopt2.core", None, None) is None
        assert finder.find_spec("lumopt2.missing", None, None) is None
        assert finder.find_spec("lumopt2.sub.deep", None, None) is None

    @pytest.mark.usefixtures("isolated_lumapi_state")
    def test_bootstrap_full_flow(self, monkeypatch, tmp_path):
        """Bootstrap loads the installed lumapi and registers the bundled finder without touching ``sys.path``."""
        install_dir = _make_install_with_lumapi(tmp_path)
        bundled_lumopt2_dir = install_dir / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir()
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")

        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))
        original_sys_path = list(sys.path)
        monkeypatch.setattr(sys, "path", list(original_sys_path), raising=False)

        lumcore._ensure_lumapi_loaded()

        assert Path(sys.modules["lumapi"].__file__).resolve() == (install_dir / "api" / "python" / "lumapi.py").resolve()
        assert sys.path == original_sys_path
        assert any(isinstance(finder, lumcore._BundledLumopt2Finder) for finder in sys.meta_path)

    @pytest.mark.usefixtures("isolated_lumapi_state")
    def test_bootstrap_without_bundled_lumopt2(self, monkeypatch, tmp_path):
        """Bootstrap loads lumapi but registers no finder when the install lacks ``api/python/lumopt2``."""
        install_dir = _make_install_with_lumapi(tmp_path)
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumcore._ensure_lumapi_loaded()

        assert "lumapi" in sys.modules
        assert not any(isinstance(finder, lumcore._BundledLumopt2Finder) for finder in sys.meta_path)

    @pytest.mark.usefixtures("isolated_lumapi_state")
    def test_bootstrap_raises_when_conflicting_lumopt2_preloaded(self, monkeypatch, tmp_path):
        """Bootstrap raises before loading lumapi when ``lumopt2`` is already loaded from elsewhere."""
        install_dir = _make_install_with_lumapi(tmp_path)
        bundled_lumopt2_dir = install_dir / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir()
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 1\n", encoding="utf-8")

        conflicting = types.ModuleType("lumopt2")
        conflicting.__file__ = "C:/fake/path/lumopt2/__init__.py"
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))
        sys.modules["lumopt2"] = conflicting  # Restored by isolated_lumapi_state; see its docstring.

        with pytest.raises(RuntimeError, match="A different 'lumopt2' module is already loaded"):
            lumcore._ensure_lumapi_loaded()

        assert "lumapi" not in sys.modules

    @pytest.mark.usefixtures("isolated_lumapi_state")
    def test_import_lumopt2_loads_lumapi_and_bundled_lumopt2(self, monkeypatch, tmp_path):
        """Load ``lumapi`` and return the bundled ``lumopt2`` when ``import lumopt2`` is the first use."""
        install_dir = _make_install_with_lumapi(tmp_path)
        bundled_lumopt2_dir = install_dir / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir()
        (bundled_lumopt2_dir / "__init__.py").write_text("x = 'bundled'\n", encoding="utf-8")
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: str(install_dir))

        lumopt2_module = importlib.import_module("lumopt2")

        assert lumopt2_module.x == "bundled"
        assert Path(lumopt2_module.__file__).resolve() == (bundled_lumopt2_dir / "__init__.py").resolve()
        assert lumcore._lumapi_module is sys.modules["lumapi"]

    def test_namespace_alias_import_returns_top_level_lumopt2(self, monkeypatch):
        """Importing namespaced lumopt2 returns the top-level lumopt2 module."""
        fake_lumopt2 = types.ModuleType("lumopt2")
        fake_lumopt2.__file__ = "C:/fake/path/lumopt2/__init__.py"
        fake_lumopt2.marker = "fake-lumopt2"

        monkeypatch.setitem(sys.modules, "lumopt2", fake_lumopt2)
        monkeypatch.delitem(sys.modules, "ansys.lumerical.core.lumopt2", raising=False)

        aliased_module = importlib.import_module("ansys.lumerical.core.lumopt2")

        assert aliased_module is fake_lumopt2
        assert getattr(aliased_module, "marker") == "fake-lumopt2"

    def test_namespace_alias_raises_clear_error_when_lumopt2_unavailable(self, monkeypatch):
        """Alias raises a descriptive ModuleNotFoundError when no bundled ``lumopt2`` is available."""
        monkeypatch.delitem(sys.modules, "lumopt2", raising=False)
        monkeypatch.delitem(sys.modules, "ansys.lumerical.core.lumopt2", raising=False)
        monkeypatch.setattr(sys, "meta_path", _meta_path_without_lumopt2_finders(), raising=False)
        monkeypatch.setattr(sys, "path", [p for p in sys.path if not Path(p, "lumopt2").is_dir()])

        with pytest.raises(ModuleNotFoundError, match="bundled 'lumopt2'") as exc_info:
            importlib.import_module("ansys.lumerical.core.lumopt2")

        assert exc_info.value.name == "lumopt2"
        assert isinstance(exc_info.value.__cause__, ModuleNotFoundError)

    @pytest.mark.usefixtures("isolated_lumapi_state")
    def test_namespace_alias_explains_missing_install(self, monkeypatch):
        """Warn and explain how to choose the installation when the alias is the first use and none is found."""
        monkeypatch.setattr(autodiscovery, "locate_lumerical_install", lambda: None)
        monkeypatch.setattr(sys, "path", [p for p in sys.path if not Path(p, "lumopt2").is_dir()])

        with (
            pytest.warns(UserWarning, match="Lumerical installation not found"),
            pytest.raises(ModuleNotFoundError, match=r"set_lumerical_install\(\)") as exc_info,
        ):
            importlib.import_module("ansys.lumerical.core.lumopt2")

        assert exc_info.value.name == "lumopt2"
        assert "lumapi" not in sys.modules

    def test_namespace_alias_propagates_unrelated_module_not_found(self, monkeypatch, tmp_path):
        """Do not rewrap ``ModuleNotFoundError`` for dependencies of ``lumopt2`` itself.

        If bundled lumopt2 imports something that is missing, the user should see the
        actual missing-dependency error, not a generic "bundled lumopt2 not available"
        message that would be false.
        """
        bundled_lumopt2_dir = tmp_path / "v261" / "api" / "python" / "lumopt2"
        bundled_lumopt2_dir.mkdir(parents=True)
        (bundled_lumopt2_dir / "__init__.py").write_text(
            "import definitely_not_a_real_package\n",
            encoding="utf-8",
        )

        monkeypatch.setattr(sys, "meta_path", _meta_path_without_lumopt2_finders(), raising=False)
        lumcore._install_bundled_lumopt2_finder(str(bundled_lumopt2_dir))
        monkeypatch.delitem(sys.modules, "lumopt2", raising=False)
        monkeypatch.delitem(sys.modules, "ansys.lumerical.core.lumopt2", raising=False)

        with pytest.raises(ModuleNotFoundError) as exc_info:
            importlib.import_module("ansys.lumerical.core.lumopt2")

        assert exc_info.value.name == "definitely_not_a_real_package"
        assert "bundled 'lumopt2'" not in str(exc_info.value)
