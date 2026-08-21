"""
Tests for Linear Resource Ownership & Borrow Checker.
"""

import pytest
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.semantics.checker import TypeChecker
from axiom.compiler.semantics.borrow import OwnershipError


def test_linear_resource_consumed_valid():
    src = """
    linear struct Asset {
        val: u64
    }

    fn consume_asset(a: Asset) -> u64 {
        return a.val;
    }

    fn test() {
        let x = Asset { val: 100 };
        consume_asset(x);
    }
    """
    program = parse_source(src)
    checker = TypeChecker()
    checker.check_program(program)


def test_linear_resource_double_spend_fails():
    src = """
    linear struct Asset {
        val: u64
    }

    fn consume_asset(a: Asset) -> u64 {
        return a.val;
    }

    fn test_bad() {
        let x = Asset { val: 100 };
        consume_asset(x);
        consume_asset(x); // Double-spend error!
    }
    """
    program = parse_source(src)
    checker = TypeChecker()
    with pytest.raises(OwnershipError) as exc_info:
        checker.check_program(program)
    assert "Double-spending" in str(exc_info.value) or "consumed" in str(exc_info.value)
