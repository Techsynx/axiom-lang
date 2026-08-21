"""
Automated regression tests for Feature 7: Error Handling Semantics (Undefined Functions, Assertions, Zero-Division).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter, RuntimeError as AxiomRuntimeError


def test_v1_errors_happy_vm_and_native():
    code = open("tests/v1/07_errors_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 10

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/07_errors_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/07_errors_happy.c', '-o', 'tests/v1/07_errors_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/07_errors_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 10): 10" in run_res.stdout


def test_v1_errors_undefined_fn_rejected():
    code = open("tests/v1/07_err_undefined_fn.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Undefined function: 'non_existent_function'"):
        checker.check_program(program)


def test_v1_errors_assert_failure_panics():
    code = open("tests/v1/07_err_assert_fail.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    vm = AxiomInterpreter()
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="AssertionError: Balance must be strictly less than 50"):
        vm.run_function("main", [])


def test_v1_errors_div_by_zero_panics():
    code = open("tests/v1/07_err_div_zero.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    vm = AxiomInterpreter()
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Division by zero error"):
        vm.run_function("main", [])
