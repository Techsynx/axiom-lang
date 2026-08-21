"""
Automated regression tests for Feature 1: Variables, Types (int, float, bool, str), Mutability & Print.
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_v1_variables_happy_typecheck_and_interpret():
    code = open("tests/v1/01_variables_happy.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    checker.check_program(program)

    # Run in VM
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 15


def test_v1_variables_happy_native_c_compilation():
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    code = open("tests/v1/01_variables_happy.ax", "r").read()
    program = parse_source(code)
    c_code = CCodeGen().compile(program)
    open("tests/v1/01_variables_happy.c", "w").write(c_code)

    c_res = subprocess.run([gcc, '-O3', 'tests/v1/01_variables_happy.c', '-o', 'tests/v1/01_variables_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/01_variables_happy.exe')], env=env, capture_output=True, text=True)
    assert run_res.returncode == 15
    assert "Axiom v1 Variable System Operational" in run_res.stdout


def test_v1_variables_immutable_assign_rejected():
    code = open("tests/v1/01_err_immutable_assign.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Cannot assign to immutable variable"):
        checker.check_program(program)


def test_v1_variables_type_mismatch_rejected():
    code = open("tests/v1/01_err_type_mismatch.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Cannot assign type"):
        checker.check_program(program)


def test_v1_variables_redeclaration_rejected():
    code = open("tests/v1/01_err_redeclaration.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="already declared in this scope"):
        checker.check_program(program)


def test_v1_variables_undefined_var_rejected():
    code = open("tests/v1/01_err_undefined_var.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Undefined variable"):
        checker.check_program(program)


def test_v1_variables_edge_cases_vm_and_native():
    code = open("tests/v1/01_variables_edge_cases.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    vm_res = vm.run_function("main", [])
    assert vm_res == -9223372036854775808

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/01_variables_edge_cases.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/01_variables_edge_cases.c', '-o', 'tests/v1/01_variables_edge_cases.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/01_variables_edge_cases.exe')], env=env, capture_output=True, text=True)
    assert "Wrapped (Max Int + 1): -9223372036854775808" in run_res.stdout
    assert "Wrapped (Min Int - 1): 9223372036854775807" in run_res.stdout
