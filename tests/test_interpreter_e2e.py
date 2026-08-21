"""
End-to-End integration tests running experimental prototype files.
"""

import pytest
import os
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker
from axiom.compiler.backend.interpreter import AxiomInterpreter


def test_e2e_zk_verifier():
    path = "experimental/01_zero_knowledge_verifier.ax"
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    program = parse_source(src, path)
    TypeChecker().check_program(program)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 42 * 42 + 7


def test_e2e_neural_network_autodiff():
    path = "experimental/02_neural_network_autodiff.ax"
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    program = parse_source(src, path)
    TypeChecker().check_program(program)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    # d/dx((x-3)^2) at x=5 is 2*(5-3) = 4.0
    assert abs(res - 4.0) < 1e-5


def test_e2e_linear_asset_transfer():
    path = "experimental/03_linear_asset_transfer.ax"
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    program = parse_source(src, path)
    TypeChecker().check_program(program)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 1000


def test_e2e_formal_verification_invariants():
    path = "experimental/04_formal_verification_invariants.ax"
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    program = parse_source(src, path)
    TypeChecker(enable_smt_proofs=True).check_program(program)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == 100


def test_e2e_effects():
    path = "experimental/05_high_performance_web_effects.ax"
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    program = parse_source(src, path)
    TypeChecker().check_program(program)
    vm = AxiomInterpreter()
    vm.load_program(program)
    res = vm.run_function("main", [])
    assert res == "Alice (Admin)"
