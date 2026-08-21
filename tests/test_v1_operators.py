"""
Automated regression tests for Feature 2: Arithmetic, Comparison & Logical Operators with Precedence.
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_v1_operators_happy_vm_and_native():
    code = open("tests/v1/02_operators_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 142

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/02_operators_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/02_operators_happy.c', '-o', 'tests/v1/02_operators_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/02_operators_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total Sum (Expected 142): 142" in run_res.stdout


def test_v1_operators_logical_non_bool_rejected():
    code = open("tests/v1/02_err_logical_non_bool.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Logical operators require boolean operands"):
        checker.check_program(program)


def test_v1_operators_relational_incompatible_rejected():
    code = open("tests/v1/02_err_relational_incompatible.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Relational operator.*requires numeric operands"):
        checker.check_program(program)


def test_v1_operators_arithmetic_bool_rejected():
    code = open("tests/v1/02_err_arithmetic_bool.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Arithmetic operator.*requires numeric operands"):
        checker.check_program(program)


def test_v1_operators_unary_not_int_rejected():
    code = open("tests/v1/02_err_unary_not_int.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Logical NOT requires bool operand"):
        checker.check_program(program)
