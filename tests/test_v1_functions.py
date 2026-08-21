"""
Automated regression tests for Feature 4: Functions (params, return values, direct & mutual recursion, deep recursion, limits).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter, RuntimeError as AxiomRuntimeError


def test_v1_functions_happy_vm_and_native():
    code = open("tests/v1/04_functions_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 217

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/04_functions_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/04_functions_happy.c', '-o', 'tests/v1/04_functions_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/04_functions_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 217): 217" in run_res.stdout


def test_v1_functions_deep_recursion_success():
    code = open("tests/v1/04_deep_recursion.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test (300 call frames)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 45150

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/04_deep_recursion.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/04_deep_recursion.c', '-o', 'tests/v1/04_deep_recursion.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/04_deep_recursion.exe')], env=env, capture_output=True, text=True)
    assert "Recursive sum 1..300 (Expected 45150): 45150" in run_res.stdout


def test_v1_functions_wrong_arg_count_rejected():
    code = open("tests/v1/04_err_wrong_arg_count.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Function expected 2 argument"):
        checker.check_program(program)


def test_v1_functions_wrong_arg_type_rejected():
    code = open("tests/v1/04_err_wrong_arg_type.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Argument 1 type mismatch: expected 'f64', got 'str'"):
        checker.check_program(program)


def test_v1_functions_missing_return_rejected():
    code = open("tests/v1/04_err_missing_return.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="must return a value of type 'i64'"):
        checker.check_program(program)


def test_v1_functions_recursion_limit_clean_halt():
    code = open("tests/v1/04_err_infinite_recursion.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # Test with small limit to verify clean halt
    vm = AxiomInterpreter(max_call_depth=50)
    vm.load_program(program)
    with pytest.raises(AxiomRuntimeError, match="Maximum recursion depth.*exceeded"):
        vm.run_function("main", [])
