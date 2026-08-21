"""
Automated regression tests for Feature 3: Control Flow (if/else, while, for, break, continue, boundary ranges).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter, RuntimeError as AxiomRuntimeError


def test_v1_control_flow_happy_vm_and_native():
    code = open("tests/v1/03_control_flow_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 37

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/03_control_flow_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/03_control_flow_happy.c', '-o', 'tests/v1/03_control_flow_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/03_control_flow_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 37): 37" in run_res.stdout


def test_v1_control_flow_non_bool_if_rejected():
    code = open("tests/v1/03_err_non_bool_condition.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="If condition must be 'bool'"):
        checker.check_program(program)


def test_v1_control_flow_infinite_loop_gas_limit():
    code = open("tests/v1/03_err_infinite_loop.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # Small gas limit to halt immediately
    vm = AxiomInterpreter(gas_limit=500)
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Gas limit exceeded"):
        vm.run_function("main", [])


def test_v1_control_flow_div_zero_in_loop():
    code = open("tests/v1/03_err_loop_div_zero.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    vm = AxiomInterpreter()
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Division by zero error"):
        vm.run_function("main", [])
