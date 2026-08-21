"""
Automated regression tests for Feature 8: String Formatting & Basic I/O.
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_v1_strings_happy_vm_and_native():
    code = open("tests/v1/08_strings_happy.ax", "r").read()
    program = parse_source(code)
    TypeChecker(enable_smt_proofs=False).check_program(program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 42

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(program)
    open("tests/v1/08_strings_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v1/08_strings_happy.c', '-o', 'tests/v1/08_strings_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v1/08_strings_happy.exe')], env=env, capture_output=True, text=True)
    assert "Concatenated String: Hello, World of Axiom!" in run_res.stdout


def test_v1_strings_subtraction_rejected():
    code = open("tests/v1/08_err_string_subtraction.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Arithmetic operator '-' requires numeric operands"):
        checker.check_program(program)


def test_v1_strings_add_int_rejected():
    code = open("tests/v1/08_err_string_add_int.ax", "r").read()
    program = parse_source(code)
    checker = TypeChecker(enable_smt_proofs=False)
    with pytest.raises(TypeError, match="Arithmetic operator.*requires numeric operands"):
        checker.check_program(program)
