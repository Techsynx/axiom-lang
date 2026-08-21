"""
Tests for Axiom Parser.
"""

import pytest
from axiom.compiler.frontend.parser import parse_source
from axiom.compiler.frontend.ast import (
    Program, FunctionDecl, StructDecl, CircuitDecl, EffectDecl,
    BinaryExpr, LetStmt, AssertStmt
)


def test_parse_contract_function():
    src = """
    pure fn divide(a: u64, b: u64) -> u64
        requires b > 0
        ensures result <= a
    {
        a / b
    }
    """
    program = parse_source(src)
    assert len(program.items) == 1
    fn = program.items[0]
    assert isinstance(fn, FunctionDecl)
    assert fn.name == "divide"
    assert fn.is_pure is True
    assert len(fn.contracts) == 2


def test_parse_circuit():
    src = """
    circuit MerkleCheck {
        input public root: Field<BN254>;
        input private leaf: Field<BN254>;
        constraint {
            assert(leaf == root);
        }
    }
    """
    program = parse_source(src)
    assert len(program.items) == 1
    circuit = program.items[0]
    assert isinstance(circuit, CircuitDecl)
    assert circuit.name == "MerkleCheck"
    assert len(circuit.inputs) == 2


def test_parse_linear_struct():
    src = """
    pub linear struct Coin {
        amount: u64,
        id: u128
    }
    """
    program = parse_source(src)
    s = program.items[0]
    assert isinstance(s, StructDecl)
    assert s.is_linear is True
    assert len(s.fields) == 2
