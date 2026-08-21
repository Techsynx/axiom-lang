"""
Automated regression tests for Feature 9: Production CLI Polish & Error Diagnostics.
"""

import pytest
import subprocess
import sys
import os


def test_v1_cli_nonexistent_file_run_clean_error():
    res = subprocess.run([sys.executable, "axiom.py", "run", "tests/v1/non_existent_file.ax"], capture_output=True, text=True)
    assert res.returncode == 1
    assert "error: File 'tests/v1/non_existent_file.ax' not found." in res.stdout
    assert "Traceback" not in res.stderr
    assert "Traceback" not in res.stdout


def test_v1_cli_nonexistent_file_check_clean_error():
    res = subprocess.run([sys.executable, "axiom.py", "check", "tests/v1/non_existent_file.ax"], capture_output=True, text=True)
    assert res.returncode == 1
    assert "error: File 'tests/v1/non_existent_file.ax' not found." in res.stdout
    assert "Traceback" not in res.stderr
    assert "Traceback" not in res.stdout


def test_v1_cli_nonexistent_file_build_clean_error():
    res = subprocess.run([sys.executable, "axiom.py", "build", "tests/v1/non_existent_file.ax"], capture_output=True, text=True)
    assert res.returncode == 1
    assert "error: File 'tests/v1/non_existent_file.ax' not found." in res.stdout
    assert "Traceback" not in res.stderr
    assert "Traceback" not in res.stdout


def test_v1_cli_syntax_error_diagnostic_span():
    res = subprocess.run([sys.executable, "axiom.py", "check", "tests/v1/09_err_syntax.ax"], capture_output=True, text=True)
    assert res.returncode == 1
    assert "Unexpected token in expression: ; (SEMICOLON)" in res.stdout
    assert "--> tests/v1/09_err_syntax.ax:2:18" in res.stdout
    assert "Traceback" not in res.stderr
    assert "Traceback" not in res.stdout
