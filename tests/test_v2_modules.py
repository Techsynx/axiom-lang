"""
Automated regression tests for v2 Feature 1: Multi-File Modules (Imports, Symbols, Circular Detection, Deduplication).
"""

import pytest
import os
import subprocess
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.frontend.module_loader import ModuleLoader, ModuleError
from axiom.compiler.semantics.checker import TypeChecker, TypeError
from axiom.compiler.backend.c_llvm import CCodeGen
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_v2_modules_3_file_happy_vm_and_native():
    file_path = "tests/v2/01_modules_happy.ax"
    code = open(file_path, "r").read()
    program = parse_source(code, file_path)
    resolved_program = ModuleLoader().resolve_program(program, file_path)
    TypeChecker(enable_smt_proofs=False).check_program(resolved_program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(resolved_program)
    res = vm.run_function("main", [])
    assert res == 250

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(resolved_program)
    open("tests/v2/01_modules_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v2/01_modules_happy.c', '-o', 'tests/v2/01_modules_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v2/01_modules_happy.exe')], env=env, capture_output=True, text=True)
    assert "Total (Expected 250): 250" in run_res.stdout


def test_v2_modules_double_import_deduplication():
    file_path = "tests/v2/01_double_import_happy.ax"
    code = open(file_path, "r").read()
    program = parse_source(code, file_path)
    resolved_program = ModuleLoader().resolve_program(program, file_path)
    TypeChecker(enable_smt_proofs=False).check_program(resolved_program)

    # 1. VM test
    vm = AxiomInterpreter()
    vm.load_program(resolved_program)
    res = vm.run_function("main", [])
    assert res == 300

    # 2. Native C test
    gcc = os.path.abspath('w64devkit/bin/gcc.exe')
    env = dict(os.environ)
    env['PATH'] = os.path.abspath('w64devkit/bin') + ';' + env.get('PATH', '')

    c_code = CCodeGen().compile(resolved_program)
    open("tests/v2/01_double_import_happy.c", "w").write(c_code)
    c_res = subprocess.run([gcc, '-O3', 'tests/v2/01_double_import_happy.c', '-o', 'tests/v2/01_double_import_happy.exe'], env=env, capture_output=True, text=True)
    assert c_res.returncode == 0

    run_res = subprocess.run([os.path.abspath('tests/v2/01_double_import_happy.exe')], env=env, capture_output=True, text=True)
    assert "Multiply (Expected 300): 300" in run_res.stdout


def test_v2_modules_circular_import_rejected():
    file_path = "tests/v2/01_err_circular_import.ax"
    code = open(file_path, "r").read()
    program = parse_source(code, file_path)
    with pytest.raises(ModuleError, match="Circular import detected"):
        ModuleLoader().resolve_program(program, file_path)


def test_v2_modules_missing_symbol_rejected():
    file_path = "tests/v2/01_err_missing_symbol.ax"
    code = open(file_path, "r").read()
    program = parse_source(code, file_path)
    with pytest.raises(ModuleError, match="Symbol 'non_existent_func' not found"):
        ModuleLoader().resolve_program(program, file_path)
