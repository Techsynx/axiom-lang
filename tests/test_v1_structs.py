"""
Automated regression tests for Feature 6: Structs (Multi-Field, Nested Structs, Value Semantics, Compile-Time Field Checks, Structs with Arrays).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_v1_structs_happy_vm_and_native():
    code = open("tests/v1/06_structs_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 140

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/06_structs_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/06_structs_happy.c', '-o', 'tests/v1/06_structs_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/06_structs_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 140): 140" in run_res.stdout


def test_v1_structs_arrays_combo_vm_and_native():
    code = open("tests/v1/06_structs_arrays_combo.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 120

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/06_structs_arrays_combo.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/06_structs_arrays_combo.c', '-o', 'tests/v1/06_structs_arrays_combo.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/06_structs_arrays_combo.exe')], env=env, capture_output=True, text=True)
    assert "Grand Total (Expected 120): 120" in run_res.stdout


def test_v1_structs_nonexistent_field_rejected():
    code = open("tests/v1/06_err_nonexistent_field.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Struct 'Point' has no field named 'z'"):
        checker.check_program(program)


def test_v1_structs_field_type_mismatch_rejected():
    code = open("tests/v1/06_err_field_type_mismatch.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Field 'x' type mismatch: expected 'i64', got 'str'"):
        checker.check_program(program)
