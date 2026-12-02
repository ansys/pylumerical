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

"""Test that lumapi removes the 'Error: prompt line N:' prefix from script errors raised by '_app_call'.

- test 01: Test script errors caught in Lumerical start with the 'Error: prompt line N:' prefix
- test 02: Test '_app_call' raises the script error without the prefix
- test 03: Test '_app_call' keeps colons in the rest of the script error
"""

import pytest

import ansys.lumerical.core.lumapi as lumapi


class TestRemovePromptLineNo:
    """Test that lumapi removes the 'Error: prompt line N:' prefix from script errors."""

    def test_script_error_has_prompt_line_prefix(self, setup_fdtd):
        """Test 01: Test script errors caught in Lumerical start with the 'Error: prompt line N:' prefix."""
        setup_fdtd.eval('raw_error = ""; try{ getnamed("no_such_object", "x"); } catch(raw_error);')

        assert setup_fdtd.getv("raw_error").startswith("Error: prompt line 1: ")

    def test_app_call_removes_prompt_line_prefix(self, setup_fdtd):
        """Test 02: Test '_app_call' raises the script error without the prefix."""
        with pytest.raises(lumapi.LumApiError) as ex_info:
            setup_fdtd.getnamed("no_such_object", "x")

        assert ex_info.value.value == "In getnamed, no objects matching the name 'no_such_object' can be found"

    def test_app_call_keeps_colons_in_message(self, setup_fdtd):
        """Test 03: Test '_app_call' keeps colons in the rest of the script error."""
        setup_fdtd.addrect(name="prompt_line_rect")

        with pytest.raises(lumapi.LumApiError) as ex_info:
            setup_fdtd.setnamed("prompt_line_rect", "no:such:prop", 1)

        assert ex_info.value.value == "in setnamed, the requested property 'no:such:prop' was not found for object 'prompt_line_rect'"
