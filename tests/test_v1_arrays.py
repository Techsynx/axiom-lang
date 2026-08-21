"""
Automated regression tests for Feature 5: Arrays / Lists (Indexing, Mutation, Bounds Checking, Types).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter, RuntimeError as AxiomRuntimeError


def test_v1_arrays_happy_vm_and_native():
    code = open("tests/v1/05_arrays_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 540

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/05_arrays_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/05_arrays_happy.c', '-o', 'tests/v1/05_arrays_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/05_arrays_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 540): 540" in run_res.stdout


def test_v1_arrays_mixed_type_rejected():
    code = open("tests/v1/05_err_mixed_type_array.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Array element.*type mismatch"):
        checker.check_program(program)


def test_v1_arrays_non_int_index_rejected():
    code = open("tests/v1/05_err_non_int_index.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Array index must be an integer"):
        checker.check_program(program)


def test_v1_arrays_negative_index_bounds_error():
    code = open("tests/v1/05_err_negative_index.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    vm = AxiomInterpreter()
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Array index out of bounds: index -1"):
        vm.run_function("main", [])


def test_v1_arrays_index_too_large_bounds_error():
    code = open("tests/v1/05_err_index_too_large.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    vm = AxiomInterpreter()
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Array index out of bounds: index 10"):
        vm.run_function("main", [])
