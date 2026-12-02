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

"""Test lumapi '_verify_connection' function.

- test 01: Test '_verify_connection' function
- test 02: Test '_verify_connection' function raises 'Could not verify connection' LumApiError after close
- test 03: Test 'getObjectBySelection' raises 'Could not verify connection' LumApiError after close
"""

import pytest

import ansys.lumerical.core.lumapi as lumapi


class TestVerifyConnection:
    """Test the lumapi '_verify_connection' function."""

    def test_verify_connection(self, setup_fdtd):
        """Test 01: Test '_verify_connection' function."""
        handle = setup_fdtd.handle

        assert lumapi._verify_connection(handle)

    def test_verify_connection_raises_error(self, setup_fdtd):
        """Test 02: Test '_verify_connection' function raises 'Could not verify connection' LumApiError after close."""
        handle = setup_fdtd.handle

        setup_fdtd.close()

        with pytest.raises(lumapi.LumApiError) as ex_info:
            lumapi._verify_connection(handle)

        assert "Could not verify connection" in str(ex_info.value)

    def test_get_obj_raises_error(self):
        """Test 03: Test 'getObjectBySelection' raises 'Could not verify connection' LumApiError after close."""
        fdtd = lumapi.open("fdtd", hide=True)

        fdtd.addrect()

        _ = fdtd.getObjectBySelection()

        fdtd.close()

        with pytest.raises(lumapi.LumApiError) as ex_info:
            _ = fdtd.getObjectBySelection()

        assert "Could not verify connection" in str(ex_info.value)
