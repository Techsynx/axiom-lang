"""
Tests for SMT Formal Verification via Z3.
"""

import pytest
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker
from axiom.compiler.semantics.solver import SMTVerificationError


def test_valid_contract_passes_smt():
    src = """
    pure fn safe_add(a: u64, b: u64) -> u64
        requires a <= 50
        requires b <= 50
        ensures result <= 100
    {
        a + b
    }
    """
    program = parse_source(src)
    checker = TypeChecker(enable_smt_proofs=True)
    # Should not raise
    checker.check_program(program)


def test_invalid_contract_fails_smt():
    src = """
    pure fn faulty_divide(a: u64, b: u64) -> u64
        requires b >= 0
        ensures result < a
    {
        a + b
    }
    """
    program = parse_source(src)
    checker = TypeChecker(enable_smt_proofs=True)
    with pytest.raises(SMTVerificationError):
        checker.check_program(program)
