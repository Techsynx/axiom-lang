"""
Tests for Axiom Lexer.
"""

import pytest
from axiom.compiler.frontend.lexer import Lexer, TokenType, LexerError


def test_lex_keywords_and_symbols():
    src = "module crypto::zk; pub pure fn verify<const N: usize>(x: u64) -> bool requires x > 0 { let linear val = 42; return true; }"
    tokens = Lexer(src).tokenize()
    types = [t.type for t in tokens]

    assert TokenType.MODULE in types
    assert TokenType.PUB in types
    assert TokenType.PURE in types
    assert TokenType.FN in types
    assert TokenType.REQUIRES in types
    assert TokenType.LINEAR in types
    assert TokenType.EOF in types


def test_lex_numbers_and_strings():
    src = '100 0xFF 3.1415 1e-4 "hello world\n"'
    tokens = Lexer(src).tokenize()

    assert tokens[0].value == 100
    assert tokens[1].value == 255
    assert tokens[2].value == 3.1415
    assert tokens[3].value == 1e-4
    assert tokens[4].value == "hello world\n"


def test_lex_tensor_matmul_operator():
    src = "A @ B"
    tokens = Lexer(src).tokenize()
    assert tokens[1].type == TokenType.AT
